const path = require('path');
const { chromium, executablePath } = require('./browser.cjs');
const root = path.resolve(__dirname, '..');
(async () => {
  const browser = await chromium.launch({ executablePath, headless: true, args: ['--no-sandbox', '--enable-unsafe-swiftshader'] });
  try {
    const page = await browser.newPage({ viewport: { width: 900, height: 900 }, deviceScaleFactor: 1 });
    page.on('pageerror', error => console.error('PAGE ERROR:', error));
    page.on('requestfailed', request => console.error('REQUEST FAILED:', request.url(), request.failure()));
    await page.goto('file://' + path.join(root, '小屋.html') + '?test=1');
    await page.waitForFunction(() => window.Snowdrop?.isReady());
    for (const time of [0, 5, 10, 15, 20, 25, 30, 35, 40, 45, 50, 55, 60]) {
      if (time) await page.evaluate(() => window.Snowdrop.step(5));
      console.log(time, JSON.stringify(await page.evaluate(() => window.Snowdrop.getState())));
      if ([0, 15, 30, 40, 50, 60].includes(time)) await page.screenshot({ path: path.join(__dirname, `life-${time}.png`) });
    }
  } finally { await browser.close(); }
})().catch(error => { console.error(error); process.exitCode = 1; });
