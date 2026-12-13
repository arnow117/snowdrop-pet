const { chromium } = require('playwright-core');
(async () => {
  const browser = await chromium.launch({ executablePath: '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', headless: true, args: ['--enable-unsafe-swiftshader', '--no-sandbox'] });
  const page = await browser.newPage({ viewport: { width: 800, height: 800 } });
  page.on('pageerror', error => console.error(error));
  await page.goto('file://' + __dirname + '/integrated.html');
  await page.waitForFunction(() => window.ready && window.draw);
  for (const [name, pose] of Object.entries({ hug: { hug: 1 }, reach: { reach: 1 }, profile: { rootYaw: 1.1 } })) {
    await page.evaluate(p => window.draw(p), pose);
    await page.screenshot({ path: __dirname + '/world-' + name + '.png' });
  }
  await browser.close();
})().catch(error => { console.error(error); process.exit(1); });
