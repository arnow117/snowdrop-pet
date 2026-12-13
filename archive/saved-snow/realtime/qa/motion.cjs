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
    await page.evaluate(() => Snowdrop.command('play'));
    const trace = await page.evaluate(() => Snowdrop.trace(10));
    const hit = trace.findIndex(item => item.batHit);
    const batSamples = trace.filter(item => item.behavior === 'bat');
    console.log('bat samples', batSamples.length, 'hit', hit,
      JSON.stringify(batSamples.filter((_, i) => i % 20 === 0).map(({ time, bat, reach, strikeDistance, ball }) => ({ time, bat, reach, strikeDistance, velocity: ball.velocity }))));
    assert(hit > 0, 'no strike contact');
    assert(trace[hit].contact.distance <= 0.278 && trace[hit].contact.before > 0.278, 'impulse was not at contact');
    assert(Math.hypot(...trace[hit].ball.velocity) > 0.5, 'contact did not launch ball');
    await page.reload();
    await page.waitForFunction(() => window.Snowdrop?.isReady());
    await page.evaluate(() => Snowdrop.walkTo(-1.1, 0.6));
    const turn = await page.evaluate(() => Snowdrop.trace(0.6));
    assert(turn.some((item, i) => i && Math.abs(item.turn) > 0.2 && item.phase > turn[i - 1].phase), 'turn did not advance steps');
    await page.goto('file://' + path.join(root, '小屋.html') + '?test=1&quality=low');
    await page.waitForFunction(() => window.Snowdrop?.isReady());
    await page.evaluate(() => Snowdrop.step(2));
    assert.deepStrictEqual(errors, []);
    console.log('PASS physical paw contact, turn phase, and low quality rendering');
  } finally { await browser.close(); }
})().catch(error => { console.error(error); process.exitCode = 1; });
