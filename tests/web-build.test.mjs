import test from 'node:test';
import assert from 'node:assert/strict';
import {execFileSync, spawnSync} from 'node:child_process';
import {access, cp, mkdir, mkdtemp, readFile, readdir, rm, stat, writeFile} from 'node:fs/promises';
import {tmpdir} from 'node:os';
import {fileURLToPath} from 'node:url';
import path from 'node:path';
import vm from 'node:vm';
const root=fileURLToPath(new URL('../',import.meta.url));

test('static deploy ships only the editor, vendored libraries and public tutorial', async()=>{
  execFileSync(process.execPath,['scripts/build-web.mjs'],{cwd:root});
  const top=await readdir(path.join(root,'web-dist'));
  assert.deepEqual(top.sort(),['index.html','slide-editor']);
  const assets=await readdir(path.join(root,'web-dist/slide-editor'));
  assert.deepEqual(assets.sort(),['TUTORIAL-LICENSE.txt','browser-storage.js','desktop.js','editor.css','editor.js','enhancements.js','exports.js','pptx-editable.js','i18n.js','import-html.js','index.html','tutorial-language.js','tutorial.html','vendor'].sort());
  const html=await readFile(path.join(root,'web-dist/index.html'),'utf8');
  assert.match(html,/name="slide-studio-mode" content="web"/);
  const local=await readFile(path.join(root,'slide-editor/index.html'),'utf8');
  assert.match(local,/name="slide-studio-mode" content="local"/);
  for (const match of html.matchAll(/(?:src|href)="(\/slide-editor\/[^"#]+)"/g)) {
    assert.ok((await stat(path.join(root,'web-dist',match[1].split('?')[0]))).isFile(),match[1]);
  }
});

test('missing mode marker fails the web build without deleting existing output', async()=>{
  const fixture=await mkdtemp(path.join(tmpdir(),'slide-studio-mode-'));
  try {
    await mkdir(path.join(fixture,'scripts'));
    await mkdir(path.join(fixture,'examples/landing-page'),{recursive:true});
    await mkdir(path.join(fixture,'web-dist'));
    await cp(path.join(root,'scripts/build-web.mjs'),path.join(fixture,'scripts/build-web.mjs'));
    await cp(path.join(root,'slide-editor'),path.join(fixture,'slide-editor'),{recursive:true});
    await cp(path.join(root,'examples/landing-page/LICENSE'),path.join(fixture,'examples/landing-page/LICENSE'));
    const sourceFile=path.join(fixture,'slide-editor/index.html');
    const html=(await readFile(sourceFile,'utf8')).replace('<meta name="slide-studio-mode" content="local">','');
    await writeFile(sourceFile,html);
    await writeFile(path.join(fixture,'web-dist/index.html'),'Previous successful build');
    const result=spawnSync(process.execPath,['scripts/build-web.mjs'],{cwd:fixture,encoding:'utf8'});
    assert.equal(result.status,1,'A missing mode marker must not produce a successful deployment');
    assert.match(result.stderr,/Missing local mode marker in slide-editor\/index\.html/);
    assert.equal(await readFile(path.join(fixture,'web-dist/index.html'),'utf8'),'Previous successful build');
    assert.equal(await readFile(sourceFile,'utf8'),html);
  } finally { await rm(fixture,{recursive:true,force:true}); }
});

test('rebuilding removes stale deploy files without changing private source files', async()=>{
  const fixture=await mkdtemp(path.join(tmpdir(),'slide-studio-build-'));
  try {
    await mkdir(path.join(fixture,'scripts'));
    await mkdir(path.join(fixture,'examples/landing-page'),{recursive:true});
    await cp(path.join(root,'scripts/build-web.mjs'),path.join(fixture,'scripts/build-web.mjs'));
    await cp(path.join(root,'slide-editor'),path.join(fixture,'slide-editor'),{recursive:true});
    await cp(path.join(root,'examples/landing-page/LICENSE'),path.join(fixture,'examples/landing-page/LICENSE'));
    const privateFiles=['personal/deck.html','.slide-editor-backups/previous/deck.html','slide-editor/private.html'];
    const staleFiles=['old-deck.html','slide-editor/obsolete.js','slide-editor/vendor/obsolete.js'];
    for (const name of [...privateFiles,...staleFiles.map(name=>'web-dist/'+name)]) {
      const file=path.join(fixture,name);
      await mkdir(path.dirname(file),{recursive:true});
      await writeFile(file,'Private fixture: '+name);
    }
    const localHTML=await readFile(path.join(fixture,'slide-editor/index.html'),'utf8');
    execFileSync(process.execPath,['scripts/build-web.mjs'],{cwd:fixture});
    for (const name of privateFiles) {
      assert.equal(await readFile(path.join(fixture,name),'utf8'),'Private fixture: '+name);
    }
    for (const name of [...privateFiles,...staleFiles]) {
      await assert.rejects(access(path.join(fixture,'web-dist',name)),{code:'ENOENT'},name);
    }
    assert.equal(await readFile(path.join(fixture,'slide-editor/index.html'),'utf8'),localHTML);
    const deployed=await readFile(path.join(fixture,'web-dist/index.html'),'utf8');
    assert.match(deployed,/name="slide-studio-mode" content="web"/);
    assert.equal(await readFile(path.join(fixture,'web-dist/slide-editor/index.html'),'utf8'),deployed);
  } finally { await rm(fixture,{recursive:true,force:true}); }
});

test('offline tutorial matches the current source and generator', async()=>{
  const fixture=await mkdtemp(path.join(tmpdir(),'slide-studio-tutorial-'));
  try {
    await mkdir(path.join(fixture,'scripts'));
    await mkdir(path.join(fixture,'slide-editor'));
    await mkdir(path.join(fixture,'examples'));
    await cp(path.join(root,'scripts/build-tutorial.mjs'),path.join(fixture,'scripts/build-tutorial.mjs'));
    await cp(path.join(root,'examples/landing-page'),path.join(fixture,'examples/landing-page'),{recursive:true});
    // Generate outside the checkout so this check cannot silently repair stale output.
    execFileSync(process.execPath,['scripts/build-tutorial.mjs'],{cwd:fixture});
    const generated=await readFile(path.join(fixture,'slide-editor/tutorial.html'));
    const committed=await readFile(path.join(root,'slide-editor/tutorial.html'));
    assert.ok(generated.equals(committed),
      'Offline tutorial is out of date. Run node scripts/build-tutorial.mjs and include slide-editor/tutorial.html in the change.');
  } finally { await rm(fixture,{recursive:true,force:true}); }
});

test('offline tutorial has five lessons, embedded images and the complete upstream license', async()=>{
  const html=await readFile(path.join(root,'slide-editor/tutorial.html'),'utf8');
  assert.equal([...html.matchAll(/<section class="slide[" ]/g)].length,5);
  const images=[...html.matchAll(/<img[^>]+src="([^"]+)"/g)];
  assert.equal(images.length,6);
  assert.ok(images.every(match=>match[1].startsWith('data:image/jpeg;base64,')));
  assert.ok(!/<link[^>]+https?:|<script[^>]+src=/.test(html));
  const license=await readFile(path.join(root,'examples/landing-page/LICENSE'),'utf8');
  assert.ok(html.includes(license));
});

test('every Chinese tutorial field has complete English and Japanese copy', async()=>{
  const context={window:{}};
  vm.runInNewContext(await readFile(path.join(root,'slide-editor/tutorial-language.js'),'utf8'),context);
  const copy=context.window.slideStudioTutorialCopy;
  const html=await readFile(path.join(root,'examples/landing-page/index.html'),'utf8');
  const fields=[...html.matchAll(/<(h[123]|p|title)\b[^>]*>([\s\S]*?)<\/\1>/g)].map(match=>match[2]);
  fields.push(...[...html.matchAll(/\balt="([^"]+)"/g)].map(match=>match[1]));
  for(const field of fields.filter(text=>/\p{Script=Han}/u.test(text))){
    const entry=copy.find(row=>row[0]===field);
    assert.ok(entry,'Missing translation: '+field);
    assert.equal(entry.length,3);
    assert.ok(entry[1].trim()&&entry[2].trim());
    assert.equal((entry[1].match(/<span/g)||[]).length,(field.match(/<span/g)||[]).length);
    assert.equal((entry[2].match(/<span/g)||[]).length,(field.match(/<span/g)||[]).length);
  }
});
