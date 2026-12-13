const path = require('path');
const assert = require('assert');
const { chromium, executablePath } = require('./browser.cjs');
(async () => {
  const browser = await chromium.launch({ executablePath, headless: true, args: ['--no-sandbox', '--enable-unsafe-swiftshader'] });
  try {
    const page = await browser.newPage({ viewport: { width: 320, height: 320 } });
    await page.goto('file://' + path.resolve(__dirname, '../小屋.html') + '?test=1');
    await page.waitForFunction(() => Snowdrop?.isReady());
    await page.click('#menu');
    const bounds = await page.locator('#controls').boundingBox();
    assert(bounds.x >= 0 && bounds.y >= 0 && bounds.x + bounds.width <= 320 && bounds.y + bounds.height <= 320, JSON.stringify(bounds));
    await page.screenshot({ path: path.join(__dirname, 'layout-320.png') });
    console.log('PASS 320px menu fits', JSON.stringify(bounds));
  } finally { await browser.close(); }
})().catch(error => { console.error(error); process.exitCode = 1; });
