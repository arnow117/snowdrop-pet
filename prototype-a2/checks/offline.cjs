const { chromium } = require('playwright-core');
const path = require('path');
(async () => {
  const browser = await chromium.launch({ executablePath: '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', headless: true });
  try {
    const context = await browser.newContext({ viewport: { width: 480, height: 480 }, offline: true });
    const page = await context.newPage();
    const requests = [];
    const errors = [];
    page.on('request', request => requests.push(request.url()));
    page.on('pageerror', error => errors.push(error.message));
    await page.goto('file://' + path.resolve(__dirname, '../index.html'));
    await page.waitForFunction(() => window.snowdrop && window.snowdrop.state.frame !== 45);
    await page.mouse.move(240, 422);
    await page.mouse.down();
    await page.mouse.move(330, 422);
    await page.mouse.up();
    const x = await page.evaluate(() => window.snowdrop.state.ball.x);
    if (x < .65 || errors.length || requests.some(url => /^https?:/i.test(url))) throw Error('Offline run failed');
    console.log(JSON.stringify({ result: 'pass', offline: true, x, httpRequests: requests.filter(url => /^https?:/i.test(url)).length, errors }));
  } finally { await browser.close(); }
})().catch(error => { console.error(error); process.exitCode = 1; });
