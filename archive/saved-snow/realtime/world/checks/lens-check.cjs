const path = require('path');
const fs = require('fs');
const nodeModules = process.env.SNOWDROP_NODE_MODULES || path.resolve(__dirname, '../../../../../node_modules');
const esbuild = require(path.join(nodeModules, 'esbuild'));
const {chromium} = require(path.join(nodeModules, 'playwright-core'));
(async () => {
  const here = __dirname;
  await esbuild.build({entryPoints:[path.join(here,'lens-harness.js')], bundle:true, outfile:path.join(here,'lens-harness.bundle.js'), nodePaths:[nodeModules], loader:{'.png':'dataurl','.jpg':'dataurl','.webp':'dataurl'}});
  fs.writeFileSync(path.join(here,'lens-harness.html'), '<!doctype html><html><body><script src="lens-harness.bundle.js"></script></body></html>');
  const browser = await chromium.launch({executablePath:'/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',headless:true,args:['--no-sandbox','--enable-unsafe-swiftshader']});
  try {
    const page = await browser.newPage({viewport:{width:720,height:720},deviceScaleFactor:1});
    page.on('pageerror', e => console.error('PAGE ERROR:',e));
    page.on('console', m => {if(m.type()==='error') console.error('CONSOLE:',m.text());});
    await page.goto('file://' + path.join(here,'lens-harness.html'));
    await page.waitForFunction(() => window.ready);
    await page.waitForTimeout(1500);
    console.log('direct', await page.evaluate(() => captureDirect()));
    await page.screenshot({path:path.join(here,'lens-off.png')});
    console.log('lens', await page.evaluate(() => captureLens()));
    await page.screenshot({path:path.join(here,'lens-on.png')});
    console.log('swiftshader mean ms per frame', await page.evaluate(() => ({direct:benchmark('direct'), lens:benchmark('lens')})));
    console.log('low fallback', await page.evaluate(() => lowCheck()));
    await page.evaluate(() => roamCheck());
    await page.screenshot({path:path.join(here,'lens-roam.png')});
    console.log('resize', await page.evaluate(() => resizeCheck()));
  } finally {await browser.close();}
})().catch(e => {console.error(e);process.exitCode=1});
