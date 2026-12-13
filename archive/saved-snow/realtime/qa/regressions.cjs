const path = require('path');
const assert = require('assert');
const { chromium, executablePath } = require('./browser.cjs');
const root = path.resolve(__dirname, '..');
(async () => {
  const browser = await chromium.launch({ executablePath, headless: true, args: ['--no-sandbox', '--enable-unsafe-swiftshader'] });
  try {
    const page = await browser.newPage({ viewport: { width: 900, height: 900 } });
    const errors = [];
    page.on('pageerror', error => errors.push(error.message));
    await page.goto('file://' + path.join(root, '小屋.html') + '?test=1');
    await page.waitForFunction(() => window.Snowdrop?.isReady());
    const state = () => page.evaluate(() => Snowdrop.getState());
    const step = seconds => page.evaluate(seconds => Snowdrop.step(seconds), seconds);
    const project = (name, coords) => page.evaluate(([name, coords]) => Snowdrop.project(name, coords), [name, coords]);
    let ball = await project('ball');
    const corner = await project('ground', { x: -0.34, y: 0.665, z: -1.24 });
    await page.mouse.move(ball.x, ball.y);
    await page.mouse.down();
    await page.mouse.move(corner.x, corner.y, { steps: 12 });
    await page.waitForTimeout(1100);
    await page.mouse.up();
    let s = await state();
    assert(Math.hypot(...s.ball.velocity) < 0.01, 'stationary release retained velocity');
    let picked = false;
    for (let i = 0; i < 35; i++) {
      await step(1);
      s = await state();
      const [x, , z] = s.position;
      const outside = ((x + 1.14) / 1.02) ** 2 + ((z + 0.72) / 0.98) ** 2;
      assert(outside >= 0.995 || s.behavior === 'sleep' || s.behavior === 'settle' || s.behavior === 'waking' || s.sleep > 0.05, `crossed bed: ${JSON.stringify(s)}`);
      if (s.ball.carried) { picked = true; break; }
    }
    assert(picked, `corner ball was not collected: ${JSON.stringify(s)}`);
    console.log('PASS corner pickup and route around bed', JSON.stringify(s));
    await page.reload();
    await page.waitForFunction(() => window.Snowdrop?.isReady());
    for (const [x, z] of [[-1.28, 0.3], [-0.1, -0.85]]) {
      assert(await page.evaluate(([x, z]) => Snowdrop.walkTo(x, z), [x, z]));
      let arrived = false;
      for (let i = 0; i < 40; i++) {
        await step(0.5);
        s = await state();
        const [px, , pz] = s.position;
        assert(((px + 1.14) / 1.02) ** 2 + ((pz + 0.72) / 0.98) ** 2 >= 0.995, `walk crossed bed: ${JSON.stringify(s)}`);
        if (Math.hypot(px - x, pz - z) < 0.04) { arrived = true; break; }
      }
      assert(arrived, `walk target not reached: ${JSON.stringify(s)}`);
    }
    console.log('PASS specified cross-bed route');
    await page.reload();
    await page.waitForFunction(() => window.Snowdrop?.isReady());
    await page.evaluate(() => Snowdrop.command('sleep'));
    await step(13);
    s = await state();
    assert(s.sleep > 0.8, `not asleep: ${JSON.stringify(s)}`);
    ball = await project('ball');
    await page.mouse.move(ball.x, ball.y);
    await page.mouse.down();
    await page.mouse.move(ball.x + 45, ball.y + 5, { steps: 5 });
    await step(13);
    s = await state();
    assert(!s.ball.carried && s.sleep < 0.1 && s.behavior === 'dragLook', `held drag failed: ${JSON.stringify(s)}`);
    assert(s.position[2] > 0.15, `pet did not leave bed: ${JSON.stringify(s)}`);
    await page.waitForTimeout(1100);
    await page.mouse.up();
    s = await state();
    assert(Math.hypot(...s.ball.velocity) < 0.01, 'held release retained velocity');
    console.log('PASS sleep drag wakes, exits, remains held, releases without stale throw');
    ball = await project('ball');
    await page.mouse.move(ball.x, ball.y);
    await page.mouse.down();
    await page.mouse.move(ball.x + 50, ball.y + 10, { steps: 3 });
    await page.dispatchEvent('#canvas', 'pointerdown', { pointerId: 99, pointerType: 'touch', clientX: ball.x, clientY: ball.y });
    await page.dispatchEvent('#canvas', 'pointerup', { pointerId: 99, pointerType: 'touch', clientX: ball.x, clientY: ball.y });
    assert.strictEqual((await state()).behavior, 'dragLook', 'second pointer stole gesture');
    await page.dispatchEvent('#canvas', 'pointercancel', { pointerId: 1, pointerType: 'mouse', clientX: ball.x + 50, clientY: ball.y + 10 });
    await page.mouse.up();
    s = await state();
    assert.strictEqual(s.behavior, 'observe');
    assert(Math.hypot(...s.ball.velocity) < 0.01, 'cancel threw the ball');
    console.log('PASS pointer ownership and cancel');
    await page.keyboard.press('g');
    assert(['greet', 'walk'].includes((await state()).behavior));
    await page.keyboard.press('p');
    assert(['walk', 'putdown', 'observe'].includes((await state()).behavior));
    await page.keyboard.press('s');
    assert(['walk', 'putdown'].includes((await state()).behavior));
    await page.keyboard.press('w');
    assert(['waking', 'observe'].includes((await state()).behavior));
    await page.keyboard.press('q');
    assert.strictEqual((await state()).quiet, true);
    await page.keyboard.press('Escape');
    assert.strictEqual((await state()).quiet, false);
    await page.keyboard.press('m');
    assert.strictEqual((await state()).muted, false);
    await page.keyboard.press('c');
    await step(0.2);
    assert(Math.abs((await state()).chime) > 0.05);
    assert.deepStrictEqual(errors, []);
    console.log('PASS keyboard and no page errors');
  } finally { await browser.close(); }
})().catch(error => { console.error(error); process.exitCode = 1; });
