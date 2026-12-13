const { chromium } = require('playwright-core');
const fs = require('fs');
const path = require('path');
const assert = require('assert');
const file = 'file://' + path.resolve(__dirname, '../index.html');
const output = path.join(__dirname, 'journey');
fs.mkdirSync(output, { recursive: true });
(async () => {
  const browser = await chromium.launch({ executablePath: '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', headless: true });
  try {
    const page = await browser.newPage({ viewport: { width: 480, height: 480 } });
    const errors = [];
    page.on('pageerror', error => errors.push(error.message));
    async function open() {
      await page.goto(file);
      await page.waitForFunction(() => window.snowdrop && window.snowdrop.state.frame !== 45);
    }
    const state = () => page.evaluate(() => JSON.parse(JSON.stringify(window.snowdrop.state)));
    const shot = name => page.screenshot({ path: path.join(output, `${name}.png`) });
    await open();
    await page.mouse.move(240, 422);
    await page.mouse.down();
    await page.mouse.move(385, 420, { steps: 8 });
    let current = await state();
    assert(current.ball.x > .75, 'ground ball follows a real drag');
    await page.mouse.up();
    await shot('away');
    await page.waitForFunction(() => window.snowdrop.state.result === 'ignored');

    await open();
    await page.mouse.click(240, 240);
    await page.mouse.move(240, 422);
    await page.waitForFunction(() => window.snowdrop.state.mode === 'approach' && window.snowdrop.state.frame >= 94, null, { timeout: 8000, polling: 'raf' });
    await shot('near');
    await page.mouse.down();
    await page.mouse.move(390, 421, { steps: 2 });
    await page.mouse.up();
    await page.waitForFunction(() => window.snowdrop.state.result === 'missed');
    await shot('miss');
    current = await state();
    await page.mouse.move(current.ball.x * 480, (current.ball.z - current.ball.height) * 480);
    await page.mouse.down();
    await page.mouse.move(240, 422, { steps: 5 });
    await page.mouse.up();
    const retryStart = Date.now();
    await page.waitForFunction(() => window.snowdrop.state.mode === 'holding', null, { timeout: 6000 });
    const retryMs = Date.now() - retryStart;
    await shot('caught');
    const retryTrace = await page.evaluate(() => window.snowdrop.trace);
    assert(retryMs < 4500, `retry took ${retryMs}ms`);
    await page.waitForFunction(() => window.snowdrop.state.mode === 'holding' && window.snowdrop.state.frame >= 58 && window.snowdrop.state.frame < 64, null, { timeout: 9000, polling: 'raf' });
    await shot('tilt-before');
    await page.mouse.move(320, 347);
    await page.mouse.down();
    const initial = await state();
    const t0 = Date.now();
    await page.mouse.move(290, 357);
    const afterFirst = await state();
    const firstMoveMs = Date.now() - t0;
    assert(afterFirst.freeBall && afterFirst.ball.x < .58, 'outer-edge touch takes and moves held ball');
    await shot('tilt-first');
    await page.mouse.move(106, 418, { steps: 6 });
    await page.mouse.up();
    current = await state();
    assert(Math.abs(current.ball.x - .1583) < .015, 'short drag preserves contact offset and endpoint');
    const releaseFrames = [];
    for (let i = 0; i < 16; i++) {
      await shot(`release-${String(i).padStart(2, '0')}`);
      const sample = await state();
      releaseFrames.push({ mode: sample.mode, frame: sample.frame, x: sample.ball.x });
      await page.waitForTimeout(70);
    }
    await page.waitForFunction(() => window.snowdrop.state.mode === 'idle', null, { timeout: 5000 });
    const final = await state();
    assert(Math.abs(final.ball.x - .1583) < .015, 'short-drag endpoint remains');

    const interruptResults = [];
    for (const phase of ['nudge', 'blend-catch']) {
      await open();
      await page.mouse.click(240, 240);
      await page.waitForFunction(target => window.snowdrop.state.mode === target, phase, { timeout: 8000, polling: 'raf' });
      await page.mouse.move(240, 422);
      await page.mouse.down();
      await page.mouse.move(360, 422);
      await page.mouse.up();
      await page.waitForTimeout(600);
      const after = await state();
      const trace = await page.evaluate(() => window.snowdrop.trace);
      assert(after.result === 'missed' && !trace.some(item => item.event === 'caught'), `${phase} interruption must not catch`);
      assert(after.ball.x > .7, `${phase} interruption keeps ball position`);
      interruptResults.push({ phase, after, trace });
    }
    await open();
    await page.mouse.click(240, 240);
    await page.waitForFunction(() => window.snowdrop.state.mode === 'lifting' && window.snowdrop.state.frame >= 105 && window.snowdrop.state.frame < 110, null, { timeout: 8000, polling: 'raf' });
    const lift = await state();
    const liftY = (415 + (lift.frame - 105) * (403 - 415) / 2) / 480;
    await page.mouse.move(244, liftY * 480);
    await page.mouse.down();
    await page.mouse.move(100, 410, { steps: 4 });
    await page.mouse.up();
    const liftInterrupted = await state();
    assert(liftInterrupted.freeBall && liftInterrupted.mode === 'unlift', 'lifting drag transfers to free ball');
    await shot('lift-interrupted');
    await page.waitForTimeout(300);
    await shot('lift-retract');

    const mobile = await browser.newPage({ viewport: { width: 320, height: 568 }, isMobile: true, hasTouch: true });
    await mobile.goto(file);
    await mobile.waitForFunction(() => window.snowdrop && window.snowdrop.state.frame !== 45);
    const cdp = await mobile.context().newCDPSession(mobile);
    await cdp.send('Input.dispatchTouchEvent', { type: 'touchStart', touchPoints: [{ x: 160, y: 406, id: 1 }] });
    await cdp.send('Input.dispatchTouchEvent', { type: 'touchStart', touchPoints: [{ x: 160, y: 406, id: 1 }, { x: 165, y: 406, id: 2 }] });
    await cdp.send('Input.dispatchTouchEvent', { type: 'touchMove', touchPoints: [{ x: 160, y: 406, id: 1 }, { x: 250, y: 406, id: 2 }] });
    const second = await mobile.evaluate(() => window.snowdrop.state.ball.x);
    assert(Math.abs(second - .5) < .01, 'second finger cannot take control');
    await cdp.send('Input.dispatchTouchEvent', { type: 'touchMove', touchPoints: [{ x: 80, y: 400, id: 1 }, { x: 250, y: 406, id: 2 }] });
    await mobile.waitForFunction(() => window.snowdrop.state.ball.x < .3, null, { timeout: 1500 });
    const moved = await mobile.evaluate(() => window.snowdrop.state.ball.x);
    await cdp.send('Input.dispatchTouchEvent', { type: 'touchCancel', touchPoints: [] });
    await mobile.waitForFunction(() => window.snowdrop.state.pointer === null, null, { timeout: 1500 });
    const cancelled = await mobile.evaluate(() => window.snowdrop.state.pointer);
    assert(moved < .3 && cancelled === null, 'touch follows and cancel clears pointer');
    await mobile.screenshot({ path: path.join(output, 'mobile.png') });
    assert.deepStrictEqual(errors, []);
    const evidence = { retryMs, retryTrace, firstMoveMs, initial: initial.ball, afterFirst: afterFirst.ball,
      end: current.ball, releaseFrames, interruptResults, lift: lift.frame, liftInterrupted, mobile: { second, moved, cancelled }, errors };
    fs.writeFileSync(path.join(output, 'observations.json'), JSON.stringify(evidence, null, 2));
    console.log(JSON.stringify({ result: 'pass', retryMs, firstMoveMs, initialX: initial.ball.x, firstX: afterFirst.ball.x, endX: current.ball.x,
      liftFrame: lift.frame, mobile: { second, moved }, errors }));
  } finally { await browser.close(); }
})().catch(error => { console.error(error); process.exitCode = 1; });
