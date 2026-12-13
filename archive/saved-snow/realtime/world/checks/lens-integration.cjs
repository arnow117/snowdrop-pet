const fs = require('fs');
const path = require('path');
const root = path.resolve(__dirname, '../..');
const nodeModules = process.env.SNOWDROP_NODE_MODULES || path.resolve(__dirname, '../../../../../node_modules');
const esbuild = require(path.join(nodeModules, 'esbuild'));
const { chromium } = require(path.join(nodeModules, 'playwright-core'));
(async () => {
  const result = await esbuild.build({stdin:{contents:fs.readFileSync(path.join(root, 'app/main.js'),'utf8').replace('function render() { renderer.render(scene, camera); }', 'function render() { world.render(camera, pet.root.position); }'),resolveDir:path.join(root,'app'),sourcefile:'main.js'}, bundle:true, write:false, format:'iife', platform:'browser', target:['chrome100','safari15'], nodePaths:[nodeModules], loader:{'.png':'dataurl','.jpg':'dataurl','.jpeg':'dataurl','.webp':'dataurl'}});
  const html = fs.readFileSync(path.join(root,'app/index.html'),'utf8');
  const css = fs.readFileSync(path.join(root,'app/style.css'),'utf8');
  const file = path.join(__dirname,'lens-integration.html');
  fs.writeFileSync(file,html.replace('/* STYLES */',css).replace('/* SCRIPT */',result.outputFiles[0].text.replace(/<\/script/gi,'<\\/script')));
  const browser = await chromium.launch({executablePath:'/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',headless:true,args:['--no-sandbox','--enable-unsafe-swiftshader']});
  try {
    const page = await browser.newPage({viewport:{width:900,height:900},deviceScaleFactor:1});
    page.on('pageerror', error => console.error('PAGE ERROR:',error));
    await page.goto('file://' + file + '?test=1');
    await page.waitForFunction(() => window.Snowdrop && document.querySelector('#room').classList.contains('ready'));
    await page.screenshot({path:path.join(__dirname,'lens-integration.png')});
    console.log('initial',JSON.stringify(await page.evaluate(() => window.Snowdrop.getState())));
    await page.evaluate(() => window.Snowdrop.step(30));
    await page.screenshot({path:path.join(__dirname,'lens-integration-30.png')});
    console.log('30s',JSON.stringify(await page.evaluate(() => window.Snowdrop.getState())));
  } finally { await browser.close(); }
})().catch(error => {console.error(error);process.exitCode=1});
