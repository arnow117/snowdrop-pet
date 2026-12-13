const { chromium } = require('playwright-core');
const fs = require('fs');
const path = require('path');
(async () => {
  const browser = await chromium.launch({ executablePath: '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', headless: true });
  try {
    const page = await browser.newPage({ viewport: { width: 480, height: 480 } });
    await page.goto('file://' + path.resolve(__dirname, '../index.html'));
    await page.waitForFunction(() => window.snowdrop && window.snowdrop.state.frame !== 45);
    await page.mouse.click(240, 240);
    const captures = [];
    for (const target of [90, 95]) {
      await page.waitForFunction(frame => window.snowdrop.state.mode === 'approach' && window.snowdrop.state.frame >= frame, target, { timeout: 7000, polling: 'raf' });
      const before = await page.evaluate(() => window.snowdrop.state.frame);
      await page.screenshot({ path: path.join(__dirname, `frame-${target}.png`) });
      const after = await page.evaluate(() => window.snowdrop.state.frame);
      captures.push({ target, before, after });
    }
    await page.mouse.move(240, 422);
    await page.mouse.down();
    await page.mouse.move(385, 422);
    await page.mouse.up();
    await page.waitForTimeout(150);
    await page.screenshot({ path: path.join(__dirname, 'frame-pulled.png') });
    fs.writeFileSync(path.join(__dirname, 'frames90.json'), JSON.stringify({ captures, trace: await page.evaluate(() => window.snowdrop.trace) }, null, 2));
    console.log(JSON.stringify({ captures }));
  } finally { await browser.close(); }
})().catch(error => { console.error(error); process.exitCode = 1; });
