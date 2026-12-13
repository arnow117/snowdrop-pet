const { chromium } = require('playwright-core');
const path = require('path');
(async () => {
  const browser = await chromium.launch({ executablePath: '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', headless: true });
  const page = await browser.newPage({ viewport: { width: 720, height: 720 } });
  const errors = [];
  page.on('pageerror', error => errors.push(error.message));
  await page.goto('file://' + path.resolve(__dirname, '../index.html'));
  await page.waitForFunction(() => window.snowdrop && document.querySelector('.hint').classList.contains('hidden'), null, { timeout: 12000 });
  await page.screenshot({ path: path.join(__dirname, 'idle.png') });
  console.log(JSON.stringify({ state: await page.evaluate(() => window.snowdrop.state), errors }));
  await browser.close();
})().catch(error => { console.error(error); process.exitCode = 1; });
