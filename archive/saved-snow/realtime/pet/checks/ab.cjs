const { chromium } = require('playwright-core');
(async () => {
  const browser = await chromium.launch({ executablePath: '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', headless: true, args: ['--enable-unsafe-swiftshader', '--no-sandbox'] });
  const page = await browser.newPage({ viewport: { width: 720, height: 720 } });
  const errors = [];
  page.on('pageerror', error => errors.push(String(error)));
  page.on('console', message => { if (message.type() === 'error') errors.push(message.text()); });
  await page.goto('file://' + __dirname + '/ab.html');
  await page.waitForFunction(() => window.ready && window.draw);
  for (const variant of ['baseline', 'current']) {
    for (const [name, pose] of Object.entries({ hug: { hug: 1 }, profile: { rootYaw: 1.1 }, sleep: { sleep: 1 }, reach: { reach: 1 } })) {
      await page.evaluate(([v, p]) => window.draw(v, p), [variant, pose]);
      await page.screenshot({ path: `${__dirname}/ab-${variant}-${name}.png` });
    }
  }
  for (const [name, pose] of Object.entries({ 'smile-front': { smile: 1, pat: 1, tilt: 0.13 }, 'smile-tilt': { smile: 1, wave: 1 }, 'smile-hug': { smile: 0.8, hug: 1 } })) {
    await page.evaluate(p => window.draw('current', p), pose);
    await page.screenshot({ path: `${__dirname}/${name}.png` });
  }
  for (const [name, bat] of [['back', -1], ['contact', 0], ['follow', 1]]) {
    await page.evaluate(value => window.draw('current', { reach: 1, bat: value }), bat);
    await page.screenshot({ path: `${__dirname}/bat-${name}.png` });
  }
  console.log('SwiftShader finished frame ms', JSON.stringify({ baseline: await page.evaluate(() => window.benchmark('baseline')), current: await page.evaluate(() => window.benchmark('current')) }));
  if (errors.length) throw new Error(errors.join('\n'));
  await browser.close();
})().catch(error => { console.error(error); process.exit(1); });
