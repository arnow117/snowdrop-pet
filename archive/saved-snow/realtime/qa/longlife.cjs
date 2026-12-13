const path = require('path');
const assert = require('assert');
const { chromium, executablePath } = require('./browser.cjs');
(async () => {
  const browser = await chromium.launch({ executablePath, headless: true, args: ['--no-sandbox', '--enable-unsafe-swiftshader'] });
  try {
    const page = await browser.newPage({ viewport: { width: 640, height: 640 } });
    await page.goto('file://' + path.resolve(__dirname, '../小屋.html') + '?test=1&quality=low');
    await page.waitForFunction(() => Snowdrop?.isReady());
    const samples = [];
    for (let i = 0; i < 5; i++) samples.push(...await page.evaluate(() => Snowdrop.trace(120, 1)));
    const sleeps = [];
    let current = null;
    for (const s of samples) {
      if (s.behavior === 'sleep' && !current) current = { start: s.time, end: s.time };
      else if (s.behavior === 'sleep') current.end = s.time;
      else if (current) { sleeps.push(current); current = null; }
    }
    if (current) sleeps.push(current);
    assert(sleeps.length >= 2, `too few sleeps: ${JSON.stringify(sleeps)}`);
    assert(sleeps[0].start < 70, `first sleep late: ${JSON.stringify(sleeps)}`);
    for (let i = 1; i < sleeps.length; i++) {
      assert(sleeps[i].start - sleeps[i - 1].end >= 119, `sleep interval too short: ${JSON.stringify(sleeps)}`);
      if (sleeps[i].end < 599) assert(sleeps[i].end - sleeps[i].start >= 34, `sleep too short: ${JSON.stringify(sleeps)}`);
    }
    console.log('PASS 600s sleep schedule', JSON.stringify(sleeps));
  } finally { await browser.close(); }
})().catch(error => { console.error(error); process.exitCode = 1; });
