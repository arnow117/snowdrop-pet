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
    async function fresh() {
      await page.goto('file://' + path.join(root, '小屋.html') + '?test=1');
      await page.waitForFunction(() => Snowdrop?.isReady());
    }
    const state = () => page.evaluate(() => Snowdrop.getState());
    const step = seconds => page.evaluate(seconds => Snowdrop.step(seconds), seconds);
    const inside = s => ((s.position[0] + 1.14) / 1.02) ** 2 + ((s.position[2] + 0.72) / 0.98) ** 2 < 1;
    await fresh();
    await page.evaluate(() => Snowdrop.command('sleep'));
    const trace = await page.evaluate(() => Snowdrop.trace(16, 0.1));
    const entry = trace.find(s => s.behavior === 'walk' && inside(s));
    const settle = trace.find(s => s.behavior === 'settle' && inside(s));
    const asleep = trace.find(s => s.behavior === 'sleep' && s.sleep > 0.8);
    assert(entry && settle && asleep, 'missing entry, settle, or sleep');
    for (const [label, start, action] of [
      ['entry/greet', entry.time, 'greet'],
      ['settle/chime', settle.time, 'chime'],
      ['sleep/ground', asleep.time, 'ground'],
      ['entry/sleep', entry.time, 'sleep'],
    ]) {
      await fresh();
      await page.evaluate(() => Snowdrop.command('sleep'));
      await step(start);
      assert(inside(await state()), `${label}: fixture not inside`);
      if (action === 'ground') await page.evaluate(() => Snowdrop.walkTo(0.3, 0.4));
      else await page.evaluate(name => Snowdrop.command(name), action);
      if (action === 'sleep') {
        await step(7);
        assert((await state()).sleep > 0.8, 'sleep request failed inside bed');
        await page.evaluate(() => Snowdrop.command('wake'));
      } else {
        await step(0.4);
        await page.evaluate(() => Snowdrop.command('chime'));
        await step(0.4);
        await page.evaluate(() => Snowdrop.walkTo(0.3, 0.4));
      }
      await step(9);
      const result = await state();
      assert(!inside(result), `${label} stranded in bed: ${JSON.stringify(result)}`);
      console.log('PASS bed interruption', label, JSON.stringify({ position: result.position, behavior: result.behavior }));
    }
    await fresh();
    await page.evaluate(() => Snowdrop.walkTo(0, -0.53));
    await step(1.35);
    const before = await state();
    const point = await page.evaluate(() => Snowdrop.project('ball'));
    await page.mouse.click(point.x, point.y);
    const after = await state();
    assert(before.ball.carried && after.ball.carried, 'click through pet stole hidden ball');
    console.log('PASS visible hit ordering from behind');
    assert.deepStrictEqual(errors, []);
  } finally { await browser.close(); }
})().catch(error => { console.error(error); process.exitCode = 1; });
