import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import vm from 'node:vm';
import {webcrypto} from 'node:crypto';

const source = await readFile(new URL('../slide-editor/import-html.js', import.meta.url), 'utf8');
const limit = 50 * 1024 * 1024;

function importer(globals = {}) {
  const context = {window: {}, t: text => text, ...globals};
  vm.runInNewContext(source, context);
  return context.window.slideStudioImport;
}

test('import rejects empty selections and folders without HTML', async t => {
  for (const [name, files] of [
    ['empty selection', []],
    ['only assets', [{name: 'photo.png', size: 100}]],
  ]) {
    await t.test(name, async () => {
      await assert.rejects(() => importer()(files), /请选择包含 HTML 的文件或文件夹/);
    });
  }
});

test('the import size limit counts all files before reading HTML', async () => {
  let reads = 0;
  const files = [
    {name: 'index.html', size: 1, text() { reads++; throw Error('must not read'); }},
    {name: 'first.png', size: limit / 2},
    {name: 'second.png', size: limit / 2},
  ];
  await assert.rejects(() => importer()(files), /导入文件总大小不能超过 50 MB/);
  assert.equal(reads, 0);
});

// These fixtures exercise validation and file selection only. A parser stub
// marks where real browser HTML parsing would begin; it does not emulate a DOM.
test('a selection totaling exactly 50 MiB reaches HTML parsing', async () => {
  const parsed = [];
  class DOMParser {
    parseFromString(html, type) {
      parsed.push([html, type]);
      throw Error('PARSER_REACHED');
    }
  }
  const file = {name: 'deck.HTM', size: limit, text: async () => '<section class="slide"></section>'};
  await assert.rejects(() => importer({DOMParser})([file]), /PARSER_REACHED/);
  assert.deepEqual(parsed, [['<section class="slide"></section>', 'text/html']]);
});

test('serialized HTML respects the 30 MiB output limit including the doctype', async t => {
  const outputLimit = 30 * 1024 * 1024;
  const doctype = '<!doctype html>\n';
  const opening = '<html><body><section class="slide">';
  const closing = '</section></body></html>';
  for (const extra of [0, 1]) {
    await t.test(extra ? 'one byte above the limit' : 'exactly at the limit', async () => {
      // Model the final serialized DOM independently of the small input file.
      // ASCII padding makes the character and byte counts identical here.
      const serialized = opening + ' '.repeat(outputLimit + extra - doctype.length - opening.length - closing.length) + closing;
      class DOMParser {
        parseFromString() {
          return {
            querySelector: () => ({}),
            querySelectorAll: () => [],
            documentElement: {outerHTML: serialized},
          };
        }
      }
      const file = {name: 'deck.html', size: 40, text: async () => '<section class="slide"></section>'};
      const run = () => importer({DOMParser, crypto: webcrypto})([file]);
      if (extra) {
        await assert.rejects(run, /导入后的 HTML 过大，请减少图片大小/);
      } else {
        const result = await run();
        assert.equal(result.path, '@import/deck.html');
        assert.equal(result.html.length, outputLimit);
        assert.ok(result.html.startsWith(doctype + opening));
        assert.ok(result.html.endsWith(closing));
      }
    });
  }
});

test('ordinary HTML without slide containers is rejected', async () => {
  class DOMParser {
    parseFromString() {
      return {querySelector(selector) { assert.equal(selector, '.slide'); return null; }};
    }
  }
  const file = {name: 'index.html', size: 30, text: async () => '<p>Not a slide deck</p>'};
  await assert.rejects(() => importer({DOMParser})([file]), /需要 \.slide 页面容器/);
});

test('folder import prefers the root index over alphabetically earlier nested pages', async () => {
  const reads = [];
  const file = relativePath => ({
    name: relativePath.split('/').at(-1), webkitRelativePath: relativePath, size: 1,
    async text() { reads.push(relativePath); return relativePath; },
  });
  class DOMParser {
    parseFromString() { throw Error('PARSER_REACHED'); }
  }
  const files = ['deck/aaa/page.html', 'deck/z.html', 'deck/INDEX.HTML'].map(file);
  await assert.rejects(() => importer({DOMParser})(files), /PARSER_REACHED/);
  assert.deepEqual(reads, ['deck/INDEX.HTML']);
});

async function importInlineStyle(css, resources = {}) {
  const style = {textContent: css};
  class DOMParser {
    parseFromString() {
      return {
        querySelector: () => ({}),
        querySelectorAll: selector => selector === 'style' ? [style] : [],
        documentElement: {outerHTML: '<html></html>'},
      };
    }
  }
  let reads = 0;
  const files = [
    {name: 'index.html', size: 1, text: async () => '<section class="slide"></section>'},
    ...Object.entries(resources).map(([name, content]) => ({
      name, size: content.length,
      async text() {
        assert.ok(++reads < 10, 'CSS import did not terminate');
        return content;
      },
    })),
  ];
  await importer({DOMParser, URL, crypto: webcrypto})(files);
  return style.textContent;
}

test('CSS imports inline quoted and unquoted URLs with nested relative imports', async t => {
  for (const reference of ['url(styles/theme.css)', 'url( styles/theme.css )', 'url("styles/theme.css")', "url('styles/theme.css')", '"styles/theme.css"']) {
    await t.test(reference, async () => {
      const css = await importInlineStyle(`@import ${reference} screen;`, {
        'styles/theme.css': '@import url(nested.css);',
        'styles/nested.css': 'h1 { color: red; }',
      });
      assert.equal(css, '@media screen {\nh1 { color: red; }\n}');
    });
  }
});

test('nested CSS imports resolve from folders containing URL-special characters', async t => {
  for (const directory of ['styles #draft', 'styles ?draft', 'styles %draft', 'styles %20draft']) {
    await t.test(directory, async () => {
      const css = await importInlineStyle(`@import "${encodeURIComponent(directory)}/theme.css";`, {
        [`${directory}/theme.css`]: '@import "nested.css";',
        [`${directory}/nested.css`]: 'h1 { color: red; }',
      });
      assert.equal(css, 'h1 { color: red; }');
    });
  }
});

test('CSS imports reject direct and indirect cycles with the offending path', async t => {
  for (const [name, resources] of [
    ['direct cycle', {'styles/theme.css': '@import url(theme.css);'}],
    ['indirect cycle', {'styles/theme.css': '@import "nested.css";', 'styles/nested.css': '@import url(theme.css);'}],
  ]) {
    await t.test(name, async () => {
      await assert.rejects(
        () => importInlineStyle('@import url(styles/theme.css);', resources),
        /Circular CSS import: styles\/theme\.css/,
      );
    });
  }
});

test('shared CSS dependencies retain each media scope and declaration order', async () => {
  // Screen and print styles may both import a common base without forming a cycle.
  const css = await importInlineStyle('@import "styles/screen.css" screen;\n@import "styles/print.css" print;', {
    'styles/screen.css': '@import "shared/base.css";\nh1 { color: blue; }',
    'styles/print.css': '@import "shared/base.css";\nh1 { color: black; }',
    'styles/shared/base.css': 'h1 { color: gray; font-size: 24px; }',
  });
  assert.equal(css, [
    '@media screen {',
    'h1 { color: gray; font-size: 24px; }',
    'h1 { color: blue; }',
    '}',
    '@media print {',
    'h1 { color: gray; font-size: 24px; }',
    'h1 { color: black; }',
    '}',
  ].join('\n'));
});

test('missing nested stylesheets report the resolved path', async () => {
  await assert.rejects(
    () => importInlineStyle('@import "styles/theme.css";', {'styles/theme.css': '@import url(missing.css);'}),
    /缺少资源，请导入完整文件夹： styles\/missing\.css/,
  );
});

test('linked stylesheets retain media conditions and resolve nested imports from their own directory', async () => {
  const styles = [];
  const links = [
    {media: 'print', getAttribute: () => '../styles/print.css', replaceWith: style => styles.push(style)},
    {media: 'screen', getAttribute: () => 'https://example.com/screen.css',
      replaceWith() { assert.fail('Remote stylesheet links must stay external'); }},
  ];
  class DOMParser {
    parseFromString() {
      return {
        querySelector: () => ({}),
        querySelectorAll: selector => selector === 'link[rel="stylesheet"]' ? links : selector === 'style' ? styles : [],
        createElement(tag) { assert.equal(tag, 'style'); return {textContent: '', media: ''}; },
        documentElement: {outerHTML: '<html></html>'},
      };
    }
  }
  const files = Object.entries({
    'deck/slides/index.html': '<section class="slide"></section>',
    'deck/styles/print.css': '@import "nested/rules.css";\nh1 { color: black; }',
    'deck/styles/nested/rules.css': '.slide { break-after: page; }',
  }).map(([webkitRelativePath, content]) => ({
    name: webkitRelativePath.split('/').at(-1), webkitRelativePath,
    size: content.length, text: async () => content,
  }));
  const result = await importer({DOMParser, URL, crypto: webcrypto})(files);
  assert.equal(result.path, '@import/slides/index.html');
  assert.equal(styles.length, 1);
  assert.equal(styles[0].media, 'print');
  assert.equal(styles[0].textContent,
    '/* Imported from styles/print.css */\n.slide { break-after: page; }\nh1 { color: black; }');
});

test('remote CSS imports remain external instead of requiring local files', async () => {
  const css = '@import "https://example.com/theme.css" print;';
  assert.equal(await importInlineStyle(css), css);
});

test('URL whitespace does not turn external resources into missing local files', async () => {
  for (const reference of [
    ' https://example.com/photo.png ',
    '\t//example.com/photo.png\r',
    ' data:image/png;base64,AAAA\t',
    ' #gradient ',
    'ht\ttps://example.com/photo.png',
    ' \t ',
  ]) {
    const css = `.slide { background: url("${reference}"); }`;
    assert.equal(await importInlineStyle(css), css);
  }
  const css = '@import " https://example.com/theme.css ";';
  assert.equal(await importInlineStyle(css), css);
});

test('URL whitespace normalization preserves local filenames and missing-file errors', async () => {
  assert.equal(await importInlineStyle('@import " \ttheme.css ";', {
    'theme.css': 'h1 { color: red; }',
  }), 'h1 { color: red; }');
  // Non-ASCII spaces belong to the filename and must not be trimmed.
  assert.equal(await importInlineStyle('@import "\u00a0theme.css\u00a0";', {
    '\u00a0theme.css\u00a0': 'h1 { color: blue; }',
  }), 'h1 { color: blue; }');
  await assert.rejects(() => importInlineStyle('@import " missing.css ";'),
    /缺少资源，请导入完整文件夹： missing\.css/);
});

test('CSS comments do not cause missing-resource errors or get rewritten', async t => {
  for (const comment of [
    '/* @import "unused.css"; */',
    '/* @import url(unused.css); */',
    '/* background: url(unused.png); */',
    '/* example:\n@import "unused.css";\nbackground: url(unused.png);\n*/',
  ]) {
    await t.test(comment, async () => {
      const css = `${comment}\n@import "theme.css";`;
      assert.equal(
        await importInlineStyle(css, {'theme.css': 'h1 { color: red; }'}),
        `${comment}\nh1 { color: red; }`,
      );
    });
  }
});

test('CSS string literals containing resource syntax stay unchanged', async t => {
  for (const declaration of [
    'content: "url(missing.png)";',
    "content: 'url(missing.png)';",
    'content: "@import \'missing.css\';";',
    "content: '@import \"missing.css\";';",
    'content: "say \\"url(missing.png)\\"";',
    "content: 'say \\'url(missing.png)\\'';",
  ]) {
    await t.test(declaration, async () => {
      const css = `.slide::before { ${declaration} }\n@import "theme.css";`;
      assert.equal(
        await importInlineStyle(css, {'theme.css': 'h1 { color: red; }'}),
        `.slide::before { ${declaration} }\nh1 { color: red; }`,
      );
    });
  }
});

test('font imports infer MIME types and reuse files across URL queries and fragments', async () => {
  const style = {textContent: '@import "styles/fonts.css";'};
  class DOMParser {
    parseFromString() {
      return {
        querySelector: () => ({}),
        querySelectorAll: selector => selector === 'style' ? [style] : [],
        documentElement: {outerHTML: '<html></html>'},
      };
    }
  }
  const reads = [];
  class FileReader {
    readAsDataURL(blob) {
      reads.push(blob.type);
      blob.arrayBuffer().then(bytes => {
        this.result = `data:${blob.type};base64,${Buffer.from(bytes).toString('base64')}`;
        this.onload();
      }, error => this.onerror(error));
    }
  }
  // File pickers may leave font MIME types empty. Use binary bytes so encoding
  // mistakes cannot be hidden by a text-only fixture.
  const bytes = new Uint8Array([0, 128, 255, 65]);
  const font = name => Object.assign(new Blob([bytes]), {name});
  const files = [
    {name: 'index.html', size: 1, text: async () => '<section class="slide"></section>'},
    {name: 'styles/fonts.css', size: 300, text: async () => [
      '@font-face { font-family: Deck; src: url("../fonts/Deck%20Regular.WOFF2?v=1#regular") format("woff2"); }',
      '@font-face { font-family: DeckCopy; src: url("../fonts/Deck%20Regular.WOFF2?v=2#copy"); }',
      '@font-face { font-family: Fallback; src: url("../fonts/fallback.ttf") format("truetype"); }',
    ].join('\n')},
    font('fonts/Deck Regular.WOFF2'), font('fonts/fallback.ttf'),
  ];
  await importer({DOMParser, FileReader, Blob, URL, crypto: webcrypto})(files);
  assert.equal(style.textContent, [
    '@font-face { font-family: Deck; src: url("data:font/woff2;base64,AID/QQ==#regular") format("woff2"); }',
    '@font-face { font-family: DeckCopy; src: url("data:font/woff2;base64,AID/QQ==#copy"); }',
    '@font-face { font-family: Fallback; src: url("data:font/ttf;base64,AID/QQ==") format("truetype"); }',
  ].join('\n'));
  assert.deepEqual(reads.sort(), ['font/ttf', 'font/woff2']);
});

test('video import embeds both the local source and poster', async () => {
  // A focused DOM fixture isolates attribute rewriting from browser parsing.
  const attributes = new Map([['src', 'clip.mp4'], ['poster', 'cover.png']]);
  const video = {
    tagName: 'VIDEO',
    hasAttribute: name => attributes.has(name),
    getAttribute: name => attributes.get(name),
    setAttribute: (name, value) => attributes.set(name, value),
  };
  class DOMParser {
    parseFromString() {
      return {
        querySelector: () => ({}),
        querySelectorAll: selector => selector.includes('video[src]') ? [video] : [],
        documentElement: {outerHTML: '<html></html>'},
      };
    }
  }
  class FileReader {
    readAsDataURL(blob) {
      blob.arrayBuffer().then(bytes => {
        this.result = `data:${blob.type};base64,${Buffer.from(bytes).toString('base64')}`;
        this.onload();
      }, error => this.onerror(error));
    }
  }
  const clip = Object.assign(new Blob(['video bytes'], {type: 'video/mp4'}), {name: 'clip.mp4'});
  const cover = Object.assign(new Blob(['poster bytes'], {type: 'image/png'}), {name: 'cover.png'});
  const html = {name: 'index.html', size: 1, text: async () => '<section class="slide"><video></video></section>'};
  await importer({DOMParser, FileReader, Blob, URL, crypto: webcrypto})([html, clip, cover]);
  assert.equal(attributes.get('src'), 'data:video/mp4;base64,' + Buffer.from('video bytes').toString('base64'));
  assert.equal(attributes.get('poster'), 'data:image/png;base64,' + Buffer.from('poster bytes').toString('base64'));
});

test('inline SVG images embed local href and xlink:href resources', async () => {
  const attributes = new Map([['href', 'assets/photo.png'], ['xlink:href', 'assets/photo.png#fallback']]);
  const image = {
    hasAttribute: name => attributes.has(name),
    getAttribute: name => attributes.get(name),
    setAttribute: (name, value) => attributes.set(name, value),
  };
  class DOMParser {
    parseFromString() {
      return {
        querySelector: () => ({}),
        querySelectorAll: selector => selector === 'svg image' ? [image] : [],
        documentElement: {outerHTML: '<html></html>'},
      };
    }
  }
  let reads = 0;
  class FileReader {
    readAsDataURL(blob) {
      reads++;
      blob.arrayBuffer().then(bytes => {
        this.result = `data:${blob.type};base64,${Buffer.from(bytes).toString('base64')}`;
        this.onload();
      }, error => this.onerror(error));
    }
  }
  const photo = Object.assign(new Blob(['photo bytes'], {type:'image/png'}), {name:'assets/photo.png'});
  const html = {name:'index.html',size:1,text:async () => '<section class="slide"><svg><image/></svg></section>'};
  const run = importer({DOMParser, FileReader, Blob, URL, crypto:webcrypto});
  await run([html, photo]);
  const data = 'data:image/png;base64,' + Buffer.from('photo bytes').toString('base64');
  assert.equal(attributes.get('href'), data);
  assert.equal(attributes.get('xlink:href'), data + '#fallback');
  assert.equal(reads, 1, 'shared SVG resources should use the asset cache');

  attributes.set('href', 'missing.png');
  await assert.rejects(() => run([html]), /缺少资源，请导入完整文件夹： missing.png/);
  for (const reference of ['https://example.com/photo.png', '//example.com/photo.png', '#internal', data]) {
    attributes.clear(); attributes.set('href', reference);
    await run([html]);
    assert.equal(attributes.get('href'), reference);
  }
});
