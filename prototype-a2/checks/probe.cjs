const { chromium } = require('playwright-core');
const path = require('path');
(async () => {
  const browser = await chromium.launch({ executablePath: '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', headless: true });
  try {
    const page = await browser.newPage({ viewport: { width: 480, height: 480 } });
    const errors = [];
    page.on('pageerror', error => errors.push(error.message));
    await page.goto('file://' + path.resolve(__dirname, '../index.html'));
    await page.waitForFunction(() => window.snowdrop && window.snowdrop.state.frame !== 45);
    await page.mouse.move(240, 422);
    await page.mouse.down();
    await page.mouse.move(380, 420, { steps: 8 });
    await page.mouse.up();
    await page.screenshot({ path: path.join(__dirname, 'away.png') });
    await page.reload();
    await page.waitForFunction(() => window.snowdrop && window.snowdrop.state.frame !== 45);
    await page.mouse.click(240, 240);
    await page.waitForFunction(() => window.snowdrop.state.mode === 'holding' && window.snowdrop.state.frame >= 58 && window.snowdrop.state.frame < 64, null, { timeout: 14000, polling: 'raf' });
    await page.screenshot({ path: path.join(__dirname, 'held.png') });
    await page.mouse.move(320, 347);
    await page.mouse.down();
    for (let i = 1; i <= 6; i++) {
      await page.mouse.move(320 + (106 - 320) * i / 6, 347 + (418 - 347) * i / 6);
      if (i === 3) await page.screenshot({ path: path.join(__dirname, 'drag-mid.png') });
      await page.waitForTimeout(25);
    }
    await page.mouse.up();
    await page.screenshot({ path: path.join(__dirname, 'drag-end.png') });
    await page.waitForTimeout(400);
    await page.screenshot({ path: path.join(__dirname, 'released.png') });
    console.log(JSON.stringify({ state: await page.evaluate(() => window.snowdrop.state), trace: await page.evaluate(() => window.snowdrop.trace), errors }));
  } finally { await browser.close(); }
})().catch(error => { console.error(error); process.exitCode = 1; });
