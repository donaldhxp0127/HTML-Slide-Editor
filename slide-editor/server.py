"""Run python3 slide-editor/server.py, then open http://127.0.0.1:8765."""
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from pathlib import Path
import json, hashlib, datetime, shutil, tempfile
ROOT = Path(__file__).resolve().parent.parent
HTML_EXTENSIONS = ('.html', '.htm')
def digest(data): return hashlib.sha256(data).hexdigest()
def valid_deck_path(p):
    # Call with a resolved path so discovery and load/save agree on symlinks.
    return p.is_relative_to(ROOT) and p.suffix.lower() in HTML_EXTENSIONS and 'slide-editor' not in p.relative_to(ROOT).parts
class Handler(SimpleHTTPRequestHandler):
    def __init__(self,*args,**kwargs): super().__init__(*args,directory=str(ROOT),**kwargs)
    def reply(self,data,status=200):
        raw=json.dumps(data,ensure_ascii=False).encode(); self.send_response(status)
        self.send_header('Content-Type','application/json; charset=utf-8'); self.send_header('Content-Length',str(len(raw))); self.end_headers(); self.wfile.write(raw)
    def do_GET(self):
        if self.path=='/api/decks':
            decks=[str(p.relative_to(ROOT)) for p in ROOT.rglob('*') if p.suffix.lower() in HTML_EXTENSIONS and p.is_file() and valid_deck_path(p.resolve()) and not any(part in ('slide-editor', '.slide-editor-backups', 'dist', 'web-dist', 'node_modules', '.git') or part.endswith('.app') for part in p.relative_to(ROOT).parts)]
            return self.reply(sorted(decks,key=lambda name:(name.casefold(),name)))
        if self.path=='/': self.path='/slide-editor/index.html'
        super().do_GET()
    def do_POST(self):
        if self.headers.get('Origin') not in (None,'http://127.0.0.1:8765','http://localhost:8765'): return self.reply({'error':'来源不允许'},403)
        try:
            size=int(self.headers.get('Content-Length',0))
            if size<0: raise ValueError('无效的 Content-Length')
            if size>20000000: raise ValueError('文件过大')
            req=json.loads(self.rfile.read(size)); p=(ROOT/req['path']).resolve()
            if not valid_deck_path(p): raise ValueError('无效路径')
            raw=p.read_bytes()
            if self.path=='/api/load': return self.reply({'html':raw.decode('utf-8'),'version':digest(raw)})
            if self.path!='/api/save': return self.reply({'error':'不存在'},404)
            if req['version']!=digest(raw): return self.reply({'error':'原文件已被外部修改。请先导出当前修改，再重新打开。'},409)
            # Reject invalid HTML content before creating backups or temporary files.
            data=req['html'].encode('utf-8')
            backup=ROOT/'.slide-editor-backups'/datetime.datetime.now().strftime('%Y%m%d-%H%M%S-%f')/p.relative_to(ROOT)
            backup.parent.mkdir(parents=True,exist_ok=True); shutil.copy2(p,backup)
            tmp=None
            try:
                # Own a unique file in the same directory for atomic replacement.
                with tempfile.NamedTemporaryFile(dir=p.parent,prefix='.slide-editor-',suffix='.editor-tmp',delete=False) as output:
                    tmp=Path(output.name)
                    # Preserve permissions before writing content to the replacement file.
                    shutil.copymode(p,tmp)
                    output.write(data)
                tmp.replace(p)
            finally:
                if tmp is not None: tmp.unlink(missing_ok=True)
            self.reply({'version':digest(data),'backup':str(backup.relative_to(ROOT))})
        except Exception as e: self.reply({'error':str(e)},400)
if __name__=='__main__':
    with ThreadingHTTPServer(('127.0.0.1',8765),Handler) as httpd:
        print('Slide Studio: http://127.0.0.1:8765',flush=True)
        httpd.serve_forever()
