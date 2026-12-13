const { chromium } = require('playwright-core');
const fs = require('fs');
const path = require('path');
const assert = require('assert');
const directory = path.join(__dirname, 'handoff');
fs.mkdirSync(directory, { recursive: true });
(async () => {
  const browser = await chromium.launch({ executablePath: '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', headless: true });
  try {
    const page = await browser.newPage({ viewport: { width: 480, height: 480 } });
    const errors = [];
    page.on('pageerror', error => errors.push(error.message));
    await page.goto('file://' + path.resolve(__dirname, '../index.html'));
    await page.waitForFunction(() => window.snowdrop && window.snowdrop.state.frame !== 45);
    await page.mouse.click(240, 240);
    await page.waitForFunction(() => window.snowdrop.state.mode === 'approach' && window.snowdrop.state.frame >= 90, null, { timeout: 10000, polling: 'raf' });
    await page.evaluate(() => {
      window.catchSamples = [];
      const sample = () => {
        const s = window.snowdrop.state;
        if (!['approach', 'nudge', 'blend-catch', 'lifting'].includes(s.mode)) return;
        window.catchSamples.push({ time: performance.now(), mode: s.mode, frame: s.frame, x: s.ball.x, z: s.ball.z });
        if (s.mode !== 'lifting') requestAnimationFrame(sample);
      };
      requestAnimationFrame(sample);
    });
    for (let i = 0; i < 10; i++) {
      await page.screenshot({ path: path.join(directory, `catch-${String(i).padStart(2, '0')}.png`) });
      await page.waitForTimeout(90);
    }
    await page.waitForFunction(() => window.snowdrop.state.mode === 'holding' && window.snowdrop.state.frame >= 58 && window.snowdrop.state.frame < 64, null, { timeout: 15000 });
    await page.evaluate(() => {
      window.handoffSamples = [];
      const sample = () => {
        const s = window.snowdrop.state;
        window.handoffSamples.push({ time: performance.now(), mode: s.mode, frame: s.frame, x: s.ball.x, z: s.ball.z });
        if (window.handoffSamples.length < 360) requestAnimationFrame(sample);
      };
      requestAnimationFrame(sample);
    });
    await page.screenshot({ path: path.join(directory, 'frame-00.png') });
    await page.mouse.move(286, 334);
    await page.mouse.down();
    await page.mouse.move(106, 418, { steps: 8 });
    await page.mouse.up();
    for (let i = 1; i <= 28; i++) {
      await page.waitForTimeout(90);
      await page.screenshot({ path: path.join(directory, `frame-${String(i).padStart(2, '0')}.png`) });
    }
    const observations = await page.evaluate(() => ({ samples: window.handoffSamples, catchSamples: window.catchSamples, trace: window.snowdrop.trace, state: window.snowdrop.state }));
    const contact = observations.trace.find(item => item.event === 'contact');
    const caught = observations.trace.find(item => item.event === 'caught');
    assert(contact.frame >= 96 && caught.frame >= 99, 'contact and catch match the later paws');
    for (let i = 1; i < observations.catchSamples.length; i++) {
      assert(observations.catchSamples[i].frame >= observations.catchSamples[i - 1].frame, 'catch frames must not reverse');
    }
    assert(observations.trace.some(item => item.event === 'request-release'), 'held ball was selected');
    assert(observations.samples.some(item => item.mode === 'return-neutral'), 'head returns before release');
    assert(observations.samples.some(item => item.mode === 'handoff'), 'handoff is observable');
    const handoff = observations.samples.filter(item => item.mode === 'handoff');
    let largestStep = 0;
    for (let i = 1; i < handoff.length; i++) {
      largestStep = Math.max(largestStep, Math.hypot(handoff[i].x - handoff[i - 1].x, handoff[i].z - handoff[i - 1].z));
    }
    assert(largestStep < 0.06, `handoff jumps ${largestStep}`);
    assert(Math.abs(observations.state.ball.x - 106 / 480) < 0.01, 'short drag endpoint is retained');
    assert.deepStrictEqual(errors, []);
    fs.writeFileSync(path.join(directory, 'observations.json'), JSON.stringify({ ...observations, largestStep, errors }, null, 2));
    console.log(JSON.stringify({ result: 'pass', largestStep, endpoint: observations.state.ball.x, trace: observations.trace }));
  } finally {
    await browser.close();
  }
})().catch(error => { console.error(error); process.exitCode = 1; });
