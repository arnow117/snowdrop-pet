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
    await page.clock.install();
    async function until(predicate, maxMs) {
      for (let elapsed = 0; elapsed < maxMs; elapsed += 100) {
        if (await page.evaluate(predicate)) return;
        await page.clock.runFor(100);
      }
      throw Error('Timed out advancing candidate clock');
    }
    await page.mouse.click(240, 240);
    const outcomes = [];
    for (let cycle = 0; cycle < 8; cycle++) {
      await until(() => window.snowdrop.state.mode === 'holding' || window.snowdrop.state.result === 'ignored', 12000);
      const outcome = await page.evaluate(() => ({ mode: window.snowdrop.state.mode, result: window.snowdrop.state.result,
        fatigue: window.snowdrop.state.fatigue, trace: window.snowdrop.trace.slice(-2) }));
      outcomes.push(outcome);
      if (outcome.result === 'ignored') break;
      await page.mouse.move(240, 330);
      await page.mouse.down();
      await page.mouse.move(240, 422);
      await page.mouse.up();
      await until(() => window.snowdrop.state.mode === 'idle', 5000);
      await until(() => window.snowdrop.state.mode === 'approach' || window.snowdrop.state.result === 'ignored', 3000);
    }
    const tired = outcomes.find(outcome => outcome.trace.some(event => event.reason === 'tired'));
    assert(tired, 'repeated reachable play should sometimes be declined for fatigue');
    assert(outcomes.filter(outcome => outcome.result === 'caught').length >= 2, 'repeated play remains possible first');
    await page.clock.runFor(18000);
    await page.mouse.click(240, 240);
    await until(() => window.snowdrop.state.mode === 'holding', 12000);
    const recovered = await page.evaluate(() => ({ mode: window.snowdrop.state.mode, fatigue: window.snowdrop.state.fatigue, trace: window.snowdrop.trace }));
    assert.strictEqual(recovered.mode, 'holding');
    fs.writeFileSync(path.join(__dirname, 'fatigue.json'), JSON.stringify({ outcomes, recovered }, null, 2));
    console.log(JSON.stringify({ result: 'pass', outcomes: outcomes.map(item => ({ mode: item.mode, fatigue: item.fatigue, reason: item.trace.at(-1).reason })), recovered: recovered.mode }));
  } finally { await browser.close(); }
})().catch(error => { console.error(error); process.exitCode = 1; });
