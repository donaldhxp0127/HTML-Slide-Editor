"""Local-server regression tests; only Python's standard library is required."""
import http.client
import errno
import importlib.util
import io
import json
import os
from pathlib import Path
import runpy
import stat
import tempfile
import threading
import unittest
from unittest import mock
from contextlib import redirect_stdout


spec = importlib.util.spec_from_file_location(
    'slide_server', Path(__file__).resolve().parents[1] / 'slide-editor/server.py')
server = importlib.util.module_from_spec(spec)
spec.loader.exec_module(server)


class ServerStartupTest(unittest.TestCase):
    def test_successful_start_announces_url_and_closes_server_on_interrupt(self):
        output = io.StringIO()
        httpd = mock.MagicMock()
        httpd.__enter__.return_value = httpd
        def interrupt():
            self.assertIn('http://127.0.0.1:8765', output.getvalue())
            raise KeyboardInterrupt
        httpd.serve_forever.side_effect = interrupt
        with mock.patch('http.server.ThreadingHTTPServer', return_value=httpd) as factory:
            with redirect_stdout(output):
                with self.assertRaises(KeyboardInterrupt):
                    runpy.run_path(server.__file__, run_name='__main__')
        self.assertEqual(factory.call_args.args[0], ('127.0.0.1', 8765))
        httpd.serve_forever.assert_called_once_with()
        httpd.__exit__.assert_called_once()
        self.assertIs(httpd.__exit__.call_args.args[0], KeyboardInterrupt)

    def test_failed_bind_does_not_announce_editor_url(self):
        output = io.StringIO()
        with mock.patch('http.server.ThreadingHTTPServer', side_effect=OSError('Address already in use')):
            with redirect_stdout(output):
                with self.assertRaisesRegex(OSError, 'Address already in use'):
                    runpy.run_path(server.__file__, run_name='__main__')
        self.assertEqual(output.getvalue(), '')


class QuietHandler(server.Handler):
    def log_message(self, *args):
        pass


class LocalServerTest(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.original_root = server.ROOT
        server.ROOT = Path(self.directory.name).resolve()
        self.httpd = server.ThreadingHTTPServer(('127.0.0.1', 0), QuietHandler)
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self):
        self.httpd.shutdown()
        self.httpd.server_close()
        self.thread.join()
        server.ROOT = self.original_root
        self.directory.cleanup()

    def request(self, endpoint, body=None, headers=None, *, ensure_ascii=True):
        connection = http.client.HTTPConnection(*self.httpd.server_address, timeout=5)
        try:
            connection.request('GET' if body is None else 'POST', endpoint,
                               body=None if body is None else json.dumps(body, ensure_ascii=ensure_ascii).encode('utf-8'),
                               headers={'Content-Type': 'application/json', **(headers or {})})
            response = connection.getresponse()
            return response.status, json.loads(response.read())
        finally:
            connection.close()

    def write(self, name, content='<section class="slide">Original</section>'):
        file = server.ROOT / name
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(content, encoding='utf-8')
        return file

    def test_discovery_accepts_html_and_htm_case_insensitively(self):
        decks = ['slides/a.html', 'slides/b.htm', 'slides/c.HTML', 'slides/d.HTM']
        for name in decks + ['slides/readme.txt', 'slides/almost.xhtml',
                             'slide-editor/internal.HTML', 'web-dist/index.htm',
                             '.slide-editor-backups/old.HTML', 'dist/old.html',
                             'node_modules/demo.htm', 'Demo.app/contents.HTML']:
            self.write(name)
        status, result = self.request('/api/decks')
        self.assertEqual(status, 200)
        self.assertEqual(set(result), set(decks))

    def test_discovery_omits_symlinks_that_cannot_be_opened(self):
        with tempfile.TemporaryDirectory() as directory:
            outside = Path(directory).resolve() / 'outside.html'
            outside.write_text('<section class="slide">Outside</section>')
            local = self.write('slides/original.HTM')
            targets = {
                'allowed.html': local,
                'outside.html': outside,
                'internal.html': self.write('slide-editor/internal.html'),
                'not-html.html': self.write('slides/notes.txt'),
                'broken.html': server.ROOT / 'missing.html',
            }
            for name, target in targets.items():
                try:
                    (server.ROOT / name).symlink_to(target)
                except (OSError, NotImplementedError) as error:
                    self.skipTest('Symbolic links unavailable: ' + str(error))
            status, decks = self.request('/api/decks')
            self.assertEqual(status, 200)
            self.assertEqual(set(decks), {'allowed.html', 'slides/original.HTM'})
            for name in decks:
                status, loaded = self.request('/api/load', {'path': name})
                self.assertEqual(status, 200)
                self.assertEqual(loaded['html'], local.read_text(encoding='utf-8'))

    def test_discovery_sorts_relative_paths_ignoring_case(self):
        for name in ['z-deck/index.html', 'slides/zebra.htm', 'slides/Beta.HTML',
                     'slides/alpha.html', 'A-deck/slides.HTM']:
            self.write(name)
        status, result = self.request('/api/decks')
        self.assertEqual(status, 200)
        self.assertEqual(result, [
            'A-deck/slides.HTM', 'slides/alpha.html', 'slides/Beta.HTML',
            'slides/zebra.htm', 'z-deck/index.html',
        ])

    def test_load_save_and_backup_preserve_each_supported_extension(self):
        for extension in ['.html', '.htm', '.HTML', '.HTM']:
            with self.subTest(extension=extension):
                name = 'slides/deck' + extension
                file = self.write(name)
                original = file.read_bytes()
                status, loaded = self.request('/api/load', {'path': name})
                self.assertEqual(status, 200)
                edited = '<section class="slide">Edited</section>'
                status, saved = self.request('/api/save', {
                    'path': name, 'version': loaded['version'], 'html': edited})
                self.assertEqual(status, 200)
                self.assertEqual(file.read_text(), edited)
                backup = server.ROOT / saved['backup']
                self.assertEqual(backup.name, file.name)
                self.assertEqual(backup.read_bytes(), original)
                status, _ = self.request('/api/save', {
                    'path': name, 'version': loaded['version'], 'html': 'stale'})
                self.assertEqual(status, 409)
                self.assertEqual(file.read_text(), edited)
        self.assertFalse(list(server.ROOT.rglob('*.editor-tmp')))

    def test_consecutive_saves_retain_each_previous_revision(self):
        name = 'slides/revisions.html'
        revisions = [f'<section class="slide">Revision {i}</section>' for i in range(4)]
        file = self.write(name, revisions[0])
        status, loaded = self.request('/api/load', {'path': name})
        self.assertEqual(status, 200)
        version = loaded['version']
        backups = []
        for index, edited in enumerate(revisions[1:], start=1):
            status, saved = self.request('/api/save', {
                'path': name, 'version': version, 'html': edited,
            })
            self.assertEqual(status, 200)
            self.assertNotEqual(saved['version'], version)
            backup = server.ROOT / saved['backup']
            self.assertNotIn(backup, backups, 'Each save must keep a separate backup')
            backups.append(backup)
            self.assertEqual(file.read_text(encoding='utf-8'), edited)
            # Recheck older backups too: later saves must not overwrite them.
            self.assertEqual([p.read_text(encoding='utf-8') for p in backups], revisions[:index])
            version = saved['version']
        status, reopened = self.request('/api/load', {'path': name})
        self.assertEqual(status, 200)
        self.assertEqual(reopened, {'html': revisions[-1], 'version': version})
        self.assertEqual(set((server.ROOT / '.slide-editor-backups').rglob('*.html')), set(backups))
        self.assertFalse(list(server.ROOT.rglob('*.editor-tmp')))

    def test_unicode_paths_and_content_survive_load_save_and_backup(self):
        name = '课件 #1 100%/日本語 & résumé.HTM'
        original = '<section class="slide"><h1>你好・こんにちは・café 🌏</h1></section>\n'
        edited = '<section class="slide"><h1>修改済み 🚀</h1><p>第二行：résumé &amp; notes</p></section>\n'
        file = self.write(name, original)
        status, decks = self.request('/api/decks')
        self.assertEqual(status, 200)
        self.assertEqual(decks, [name])
        # Match browser fetch: send multibyte UTF-8, not JSON's ASCII escapes.
        status, loaded = self.request('/api/load', {'path': name}, ensure_ascii=False)
        self.assertEqual(status, 200)
        self.assertEqual(loaded['html'], original)
        status, saved = self.request('/api/save', {
            'path': name, 'version': loaded['version'], 'html': edited,
        }, ensure_ascii=False)
        self.assertEqual(status, 200)
        self.assertEqual(file.read_bytes(), edited.encode('utf-8'))
        backup = server.ROOT / saved['backup']
        self.assertEqual(backup.parts[-2:], Path(name).parts)
        self.assertEqual(backup.read_bytes(), original.encode('utf-8'))
        status, reopened = self.request('/api/load', {'path': name}, ensure_ascii=False)
        self.assertEqual(status, 200)
        self.assertEqual(reopened, {'html': edited, 'version': saved['version']})
        self.assertNotEqual(reopened['version'], loaded['version'])
        self.assertFalse(list(server.ROOT.rglob('*.editor-tmp')))

    def test_external_edits_require_reload_before_saving(self):
        name = 'slides/external-edit.html'
        file = self.write(name)
        status, loaded = self.request('/api/load', {'path': name})
        self.assertEqual(status, 200)
        original_stat = file.stat()
        external = '<section class="slide">External</section>'
        # Content changes must be detected even if size and mtime are unchanged.
        file.write_text(external, encoding='utf-8')
        os.utime(file, ns=(original_stat.st_atime_ns, original_stat.st_mtime_ns))
        self.assertEqual(file.stat().st_size, original_stat.st_size)
        self.assertEqual(file.stat().st_mtime_ns, original_stat.st_mtime_ns)
        edited = '<section class="slide">Merged edits</section>'
        status, rejected = self.request('/api/save', {
            'path': name, 'version': loaded['version'], 'html': edited,
        })
        self.assertEqual(status, 409)
        self.assertIn('原文件已被外部修改', rejected['error'])
        self.assertEqual(file.read_text(encoding='utf-8'), external)
        self.assertFalse((server.ROOT / '.slide-editor-backups').exists())
        self.assertFalse(list(server.ROOT.rglob('*.editor-tmp')))

        status, reloaded = self.request('/api/load', {'path': name})
        self.assertEqual(status, 200)
        self.assertEqual(reloaded['html'], external)
        self.assertNotEqual(reloaded['version'], loaded['version'])
        status, saved = self.request('/api/save', {
            'path': name, 'version': reloaded['version'], 'html': edited,
        })
        self.assertEqual(status, 200)
        self.assertEqual(file.read_text(encoding='utf-8'), edited)
        self.assertEqual((server.ROOT / saved['backup']).read_bytes(), external.encode('utf-8'))
        status, reopened = self.request('/api/load', {'path': name})
        self.assertEqual(status, 200)
        self.assertEqual(reopened, {'html': edited, 'version': saved['version']})
        self.assertFalse(list(server.ROOT.rglob('*.editor-tmp')))

    @unittest.skipUnless(os.name == 'posix', 'POSIX file permissions required')
    def test_save_preserves_original_file_permissions(self):
        for mode in [0o600, 0o640, 0o750]:
            with self.subTest(mode=oct(mode)):
                name = f'slides/permissions-{mode:o}.html'
                file = self.write(name)
                file.chmod(mode)
                original = file.read_bytes()
                edited = '<section class="slide">Permissions preserved</section>'
                status, saved = self.request('/api/save', {
                    'path': name, 'version': server.digest(original), 'html': edited,
                })
                self.assertEqual(status, 200)
                self.assertEqual(file.read_text(), edited)
                self.assertEqual(stat.S_IMODE(file.stat().st_mode), mode)
                backup = server.ROOT / saved['backup']
                self.assertEqual(backup.read_bytes(), original)
                self.assertEqual(stat.S_IMODE(backup.stat().st_mode), mode)
        self.assertFalse(list(server.ROOT.rglob('*.editor-tmp')))

    def test_failed_save_cleans_temporary_file_and_can_retry(self):
        name = 'slides/save-failure.html'
        file = self.write(name)
        original = file.read_bytes()
        request = {'path': name, 'version': server.digest(original),
                   'html': '<section class="slide">Retried edit</section>'}
        for target, method in [(server.shutil, 'copymode'), (Path, 'replace')]:
            with self.subTest(failure=method):
                with mock.patch.object(target, method, side_effect=OSError('Simulated save failure')):
                    status, rejected = self.request('/api/save', request)
                self.assertEqual(status, 400)
                self.assertIn('Simulated save failure', rejected['error'])
                self.assertEqual(file.read_bytes(), original)
                self.assertFalse(list(server.ROOT.rglob('*.editor-tmp')))
        backups = list((server.ROOT / '.slide-editor-backups').rglob(file.name))
        self.assertEqual(len(backups), 2)
        for backup in backups:
            self.assertEqual(backup.read_bytes(), original)
        status, saved = self.request('/api/save', request)
        self.assertEqual(status, 200)
        self.assertEqual(file.read_text(encoding='utf-8'), request['html'])
        self.assertEqual((server.ROOT / saved['backup']).read_bytes(), original)
        self.assertFalse(list(server.ROOT.rglob('*.editor-tmp')))

    def test_partial_write_failure_preserves_original_and_allows_retry(self):
        name = 'slides/partial-write.html'
        file = self.write(name)
        original = file.read_bytes()
        status, loaded = self.request('/api/load', {'path': name})
        self.assertEqual(status, 200)
        request = {'path': name, 'version': loaded['version'],
                   'html': '<section class="slide">Saved after disk space is available</section>'}
        create_temporary_file = server.tempfile.NamedTemporaryFile
        partial_writes = []

        def failing_temporary_file(*args, **kwargs):
            output = create_temporary_file(*args, **kwargs)
            write = output.write

            def partial_write(data):
                write(data[:len(data) // 2])
                output.flush()
                partial_writes.append(Path(output.name).read_bytes())
                raise OSError(errno.ENOSPC, 'Simulated disk full')

            output.write = partial_write
            return output

        # Fail after real bytes reach the temporary file, before replacement.
        with mock.patch.object(server.tempfile, 'NamedTemporaryFile', side_effect=failing_temporary_file):
            status, rejected = self.request('/api/save', request)
        self.assertEqual(status, 400)
        self.assertIn('Simulated disk full', rejected['error'])
        data = request['html'].encode('utf-8')
        self.assertEqual(partial_writes, [data[:len(data) // 2]])
        self.assertEqual(file.read_bytes(), original)
        self.assertFalse(list(server.ROOT.rglob('*.editor-tmp')))
        backups = list((server.ROOT / '.slide-editor-backups').rglob(file.name))
        self.assertEqual(len(backups), 1)
        self.assertEqual(backups[0].read_bytes(), original)
        status, reopened = self.request('/api/load', {'path': name})
        self.assertEqual(status, 200)
        self.assertEqual(reopened, loaded)

        status, saved = self.request('/api/save', request)
        self.assertEqual(status, 200)
        self.assertEqual(file.read_bytes(), data)
        self.assertNotEqual(saved['version'], loaded['version'])
        self.assertEqual((server.ROOT / saved['backup']).read_bytes(), original)
        self.assertEqual(backups[0].read_bytes(), original)
        self.assertFalse(list(server.ROOT.rglob('*.editor-tmp')))

    def test_backup_directory_failure_preserves_original_and_allows_retry(self):
        name = 'slides/backup-failure.html'
        file = self.write(name)
        original = file.read_bytes()
        status, loaded = self.request('/api/load', {'path': name})
        self.assertEqual(status, 200)
        # A regular file blocks backup directory creation on every platform.
        blocker = server.ROOT / '.slide-editor-backups'
        blocker.write_bytes(b'Existing file must not be changed')
        request = {'path': name, 'version': loaded['version'],
                   'html': '<section class="slide">Saved after retry</section>'}
        status, rejected = self.request('/api/save', request)
        self.assertEqual(status, 400)
        self.assertIn('error', rejected)
        self.assertEqual(file.read_bytes(), original)
        self.assertEqual(blocker.read_bytes(), b'Existing file must not be changed')
        self.assertFalse(list(server.ROOT.rglob('*.editor-tmp')))
        status, reopened = self.request('/api/load', {'path': name})
        self.assertEqual(status, 200)
        self.assertEqual(reopened, loaded)

        blocker.unlink()
        status, saved = self.request('/api/save', request)
        self.assertEqual(status, 200)
        self.assertEqual(file.read_text(encoding='utf-8'), request['html'])
        self.assertEqual((server.ROOT / saved['backup']).read_bytes(), original)
        self.assertFalse(list(server.ROOT.rglob('*.editor-tmp')))

    def test_save_does_not_overwrite_an_existing_temporary_file(self):
        name = 'slides/deck.html'
        file = self.write(name)
        existing = file.with_name(file.name + '.editor-tmp')
        existing.write_bytes(b'Unrelated existing file')
        status, _ = self.request('/api/save', {
            'path': name, 'version': server.digest(file.read_bytes()),
            'html': '<section class="slide">Saved edit</section>',
        })
        self.assertEqual(status, 200)
        self.assertEqual(file.read_text(encoding='utf-8'), '<section class="slide">Saved edit</section>')
        self.assertEqual(existing.read_bytes(), b'Unrelated existing file')
        self.assertEqual(list(server.ROOT.rglob('*.editor-tmp')), [existing])

    def test_invalid_request_lengths_reject_before_reading_and_allow_retry(self):
        name = 'slides/request-length.html'
        file = self.write(name)
        original = file.read_bytes()
        # Send headers alone: rejected lengths must not wait for a request body.
        for length in ['-1', 'not-a-number', '20000001']:
            with self.subTest(length=length):
                connection = http.client.HTTPConnection(*self.httpd.server_address, timeout=2)
                try:
                    connection.request('POST', '/api/save', headers={'Content-Length': length})
                    response = connection.getresponse()
                    self.assertEqual(response.status, 400)
                    self.assertIn('error', json.loads(response.read()))
                finally:
                    connection.close()
                self.assertEqual(file.read_bytes(), original)
                self.assertFalse((server.ROOT / '.slide-editor-backups').exists())
                self.assertFalse(list(server.ROOT.rglob('*.editor-tmp')))
        status, saved = self.request('/api/save', {
            'path': name, 'version': server.digest(original),
            'html': '<section class="slide">Saved after invalid requests</section>',
        })
        self.assertEqual(status, 200)
        self.assertEqual((server.ROOT / saved['backup']).read_bytes(), original)
        self.assertIn('Saved after invalid requests', file.read_text(encoding='utf-8'))

    def test_invalid_save_content_does_not_create_backups(self):
        name = 'slides/deck.html'
        file = self.write(name)
        original = file.read_bytes()
        for label, content in [
            ('missing HTML', {}),
            ('null HTML', {'html': None}),
            ('numeric HTML', {'html': 42}),
            ('array HTML', {'html': []}),
            ('object HTML', {'html': {}}),
            ('unencodable HTML', {'html': '\ud800'}),
        ]:
            with self.subTest(content=label):
                status, result = self.request('/api/save', {
                    'path': name, 'version': server.digest(original), **content,
                })
                self.assertEqual(status, 400)
                self.assertIn('error', result)
                self.assertEqual(file.read_bytes(), original)
                self.assertFalse((server.ROOT / '.slide-editor-backups').exists())
                self.assertFalse(list(server.ROOT.rglob('*.editor-tmp')))

    def test_non_html_and_internal_files_remain_rejected(self):
        for name in ['slides/readme.txt', 'slides/almost.xhtml', 'slide-editor/internal.HTM']:
            with self.subTest(name=name):
                self.write(name)
                status, _ = self.request('/api/load', {'path': name})
                self.assertEqual(status, 400)

    def test_allowed_origins_can_load_and_save(self):
        for index, origin in enumerate([None, 'http://127.0.0.1:8765', 'http://localhost:8765']):
            with self.subTest(origin=origin):
                headers = {} if origin is None else {'Origin': origin}
                name = f'slides/origin-{index}.html'
                file = self.write(name)
                original = file.read_bytes()
                status, loaded = self.request('/api/load', {'path': name}, headers)
                self.assertEqual(status, 200)
                self.assertEqual(loaded['html'].encode('utf-8'), original)
                edited = '<section class="slide">Allowed origin edit</section>'
                status, saved = self.request('/api/save', {
                    'path': name, 'version': loaded['version'], 'html': edited,
                }, headers)
                self.assertEqual(status, 200)
                self.assertEqual(file.read_text(), edited)
                self.assertEqual((server.ROOT / saved['backup']).read_bytes(), original)
        self.assertFalse(list(server.ROOT.rglob('*.editor-tmp')))

    def test_other_origins_cannot_load_or_save(self):
        name = 'slides/private.html'
        file = self.write(name)
        original = file.read_bytes()
        for origin in ['https://example.com', 'null', 'http://localhost:8766',
                       'https://localhost:8765', 'http://localhost.example.com:8765',
                       'http://127.0.0.1.example.com:8765']:
            for endpoint in ['/api/load', '/api/save']:
                with self.subTest(origin=origin, endpoint=endpoint):
                    status, result = self.request(endpoint, {
                        'path': name, 'version': server.digest(original),
                        'html': '<section class="slide">Must not be written</section>',
                    }, {'Origin': origin})
                    self.assertEqual(status, 403)
                    self.assertEqual(result, {'error': '来源不允许'})
                    self.assertEqual(file.read_bytes(), original)
                    self.assertFalse((server.ROOT / '.slide-editor-backups').exists())
                    self.assertFalse(list(server.ROOT.rglob('*.editor-tmp')))

    def assert_file_access_rejected(self, requested_path, file):
        original = file.read_bytes()
        for endpoint in ['/api/load', '/api/save']:
            with self.subTest(endpoint=endpoint, path=requested_path):
                status, result = self.request(endpoint, {
                    'path': requested_path,
                    'version': server.digest(original),
                    'html': '<section class="slide">Must not be written</section>',
                })
                self.assertEqual(status, 400)
                self.assertEqual(result, {'error': '无效路径'})
                self.assertEqual(file.read_bytes(), original)
        self.assertFalse((server.ROOT / '.slide-editor-backups').exists())
        self.assertFalse(list(file.parent.glob('*.editor-tmp')))

    def test_traversal_and_absolute_paths_cannot_access_outside_files(self):
        with tempfile.TemporaryDirectory() as directory:
            outside = Path(directory).resolve() / 'private.html'
            outside.write_text('<section class="slide">Outside document</section>')
            self.assert_file_access_rejected(str(outside), outside)
            relative = os.path.relpath(outside, server.ROOT)
            self.assertTrue(relative.startswith('..'))
            self.assert_file_access_rejected(relative, outside)

    def test_save_through_symlink_preserves_link_and_shares_conflict_detection(self):
        name = 'slides/original.html'
        target = self.write(name)
        original = target.read_bytes()
        alias = server.ROOT / 'shortcut.html'
        try:
            alias.symlink_to(name)
        except (OSError, NotImplementedError) as error:
            self.skipTest('Symbolic links unavailable: ' + str(error))
        status, loaded = self.request('/api/load', {'path': alias.name})
        self.assertEqual(status, 200)
        self.assertEqual(loaded['html'].encode('utf-8'), original)
        edited = '<section class="slide">Saved through shortcut</section>'
        status, saved = self.request('/api/save', {
            'path': alias.name, 'version': loaded['version'], 'html': edited,
        })
        self.assertEqual(status, 200)
        self.assertTrue(alias.is_symlink())
        self.assertEqual(os.readlink(alias), name)
        self.assertEqual(target.read_text(encoding='utf-8'), edited)
        backup = server.ROOT / saved['backup']
        self.assertEqual(backup.parts[-2:], ('slides', 'original.html'))
        self.assertEqual(backup.read_bytes(), original)
        for path in [name, alias.name]:
            with self.subTest(path=path):
                status, reopened = self.request('/api/load', {'path': path})
                self.assertEqual(status, 200)
                self.assertEqual(reopened, {'html': edited, 'version': saved['version']})
                status, _ = self.request('/api/save', {
                    'path': path, 'version': loaded['version'], 'html': 'Stale edit',
                })
                self.assertEqual(status, 409)
        self.assertTrue(alias.is_symlink())
        self.assertEqual(target.read_text(encoding='utf-8'), edited)
        self.assertEqual(list((server.ROOT / '.slide-editor-backups').rglob('*.html')), [backup])
        self.assertFalse(list(server.ROOT.rglob('*.editor-tmp')))

    def test_symlinks_cannot_bypass_file_access_boundaries(self):
        with tempfile.TemporaryDirectory() as directory:
            outside = Path(directory).resolve() / 'private.html'
            outside.write_text('<section class="slide">Outside document</section>')
            internal = self.write('slide-editor/internal.html')
            for name, target in [('outside.html', outside), ('internal.html', internal)]:
                alias = server.ROOT / name
                try:
                    alias.symlink_to(target)
                except (OSError, NotImplementedError) as error:
                    self.skipTest('Symbolic links unavailable: ' + str(error))
                self.assert_file_access_rejected(name, target)


if __name__ == '__main__':
    unittest.main()
