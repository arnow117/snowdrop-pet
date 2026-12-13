const { chromium } = require('playwright-core');
const fs = require('fs');
const path = require('path');
const assert = require('assert');
(async () => {
  const browser = await chromium.launch({ executablePath: '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', headless: true });
  try {
    const page = await browser.newPage({ viewport: { width: 480, height: 480 } });
    await page.goto('file://' + path.resolve(__dirname, '../index.html'));
    await page.waitForFunction(() => window.snowdrop && window.snowdrop.state.frame !== 45);
    await page.mouse.click(240, 240);
    await page.waitForFunction(() => window.snowdrop.state.mode === 'holding' && window.snowdrop.state.frame >= 58 && window.snowdrop.state.frame < 64, null, { timeout: 14000, polling: 'raf' });
    await page.mouse.move(320, 347);
    await page.mouse.down();
    const samples = [];
    const start = Date.now();
    for (let i = 1; i <= 10; i++) {
      await page.mouse.move(320 - 190 * i / 10, 347 + 71 * i / 10);
      await page.waitForTimeout(100);
      samples.push(await page.evaluate(() => ({ time: performance.now(), mode: window.snowdrop.state.mode,
        x: window.snowdrop.state.ball.x, y: window.snowdrop.state.ball.z - window.snowdrop.state.ball.height })));
    }
    await page.mouse.up();
    const end = await page.evaluate(() => ({ ball: window.snowdrop.state.ball, trace: window.snowdrop.trace }));
    assert(samples.every((sample, i) => i === 0 || sample.x < samples[i - 1].x), 'ball follows each long-drag step');
    assert(Math.abs(end.ball.x - ((130 - 30) / 480)) < .025, 'long drag retains the original grab offset');
    fs.writeFileSync(path.join(__dirname, 'long-drag.json'), JSON.stringify({ elapsedMs: Date.now() - start, samples, end }, null, 2));
    console.log(JSON.stringify({ result: 'pass', elapsedMs: Date.now() - start, firstX: samples[0].x, finalX: end.ball.x }));
  } finally { await browser.close(); }
})().catch(error => { console.error(error); process.exitCode = 1; });
