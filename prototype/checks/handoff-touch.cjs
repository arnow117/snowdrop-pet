const { chromium } = require('playwright-core');
const path = require('path');
const assert = require('assert');
(async () => {
  const browser = await chromium.launch({ executablePath: '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', headless: true });
  try {
    const page = await browser.newPage({ viewport: { width: 480, height: 480 }, hasTouch: true });
    const client = await page.context().newCDPSession(page);
    async function openAndCatch() {
      await page.goto('file://' + path.resolve(__dirname, '../index.html'));
      await page.waitForFunction(() => window.snowdrop && window.snowdrop.state.frame !== 45);
      await page.mouse.click(240, 240);
      await page.waitForFunction(() => window.snowdrop.state.mode === 'holding', null, { timeout: 12000 });
    }
    async function startDrag() {
      await client.send('Input.dispatchTouchEvent', { type: 'touchStart', touchPoints: [{ x: 240, y: 330, id: 1 }] });
      await client.send('Input.dispatchTouchEvent', { type: 'touchMove', touchPoints: [{ x: 106, y: 422, id: 1 }] });
    }
    await openAndCatch();
    await startDrag();
    await page.waitForFunction(() => window.snowdrop.state.mode === 'handoff' && window.snowdrop.state.ball.x < 0.47, null, { timeout: 6000, polling: 'raf' });
    await client.send('Input.dispatchTouchEvent', { type: 'touchCancel', touchPoints: [] });
    await page.waitForTimeout(150);
    const cancelled = await page.evaluate(() => ({ x: window.snowdrop.state.ball.x, mode: window.snowdrop.state.mode, pointer: window.snowdrop.state.pointer }));
    await page.waitForTimeout(600);
    const stable = await page.evaluate(() => window.snowdrop.state.ball.x);
    assert.strictEqual(cancelled.mode, 'idle');
    assert.strictEqual(cancelled.pointer, null);
    assert(Math.abs(stable - cancelled.x) < 0.001, 'cancel stops the handoff at its current position');

    await openAndCatch();
    await startDrag();
    await client.send('Input.dispatchTouchEvent', { type: 'touchEnd', touchPoints: [] });
    await page.waitForFunction(() => window.snowdrop.state.mode === 'handoff' && window.snowdrop.state.ball.x < 0.47, null, { timeout: 6000, polling: 'raf' });
    const point = await page.evaluate(() => ({ x: window.snowdrop.state.ball.x * 480, y: window.snowdrop.state.ball.z * 480 }));
    await client.send('Input.dispatchTouchEvent', { type: 'touchStart', touchPoints: [{ ...point, id: 2 }] });
    await client.send('Input.dispatchTouchEvent', { type: 'touchMove', touchPoints: [{ x: 350, y: 422, id: 2 }] });
    const retaken = await page.evaluate(() => ({ x: window.snowdrop.state.ball.x, mode: window.snowdrop.state.mode, pointer: !!window.snowdrop.state.pointer }));
    assert(retaken.pointer && retaken.mode === 'idle' && retaken.x > 0.7, 'new gesture retakes the moving ball');
    await client.send('Input.dispatchTouchEvent', { type: 'touchCancel', touchPoints: [] });
    console.log(JSON.stringify({ result: 'pass', cancelled, stable, retaken }));
  } finally { await browser.close(); }
})().catch(error => { console.error(error); process.exitCode = 1; });
