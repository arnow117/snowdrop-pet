const path = require('node:path');
const { pathToFileURL } = require('node:url');
const { chromium } = require('playwright-core');

(async () => {
  const browser = await chromium.launch({ headless: true });
  const errors = [];
  const network = [];
  try {
    const context = await browser.newContext({ viewport: { width: 736, height: 820 }, hasTouch: true });
    const page = await context.newPage();
    page.on('pageerror', error => errors.push(error.message));
    page.on('request', request => { if (/^https?:/.test(request.url())) network.push(request.url()); });
    await page.route(/^https?:/, route => route.abort());
    await page.goto(pathToFileURL(path.join(__dirname, 'film-preview.html')).href);
    const view = page.frameLocator('iframe');
    const stage = view.locator('.snowdrop-stage');
    const video = name => view.locator(`video[data-clip="${name}"]`);
    const current = () => view.locator('video.is-active').getAttribute('data-clip');
    await stage.waitFor();
    await page.waitForTimeout(1000);
    if (await current() !== 'attention') throw new Error('Wrong initial clip');
    const initial = await video('attention').evaluate(element => ({ time: element.currentTime, paused: element.paused, muted: element.muted, width: element.videoWidth, height: element.videoHeight, error: element.error?.message || null }));
    if (initial.time < .4 || initial.paused || !initial.muted || initial.width < 480 || initial.height !== initial.width || initial.error) throw new Error(`Autoplay failed: ${JSON.stringify(initial)}`);
    await page.screenshot({ path: path.join(__dirname, 'film-start.png') });
    for (const [label, key] of [['击个掌', 'greet'], ['拍拍球', 'play'], ['歪歪头', 'attention']]) {
      await view.getByRole('button', { name: label }).click();
      await page.waitForTimeout(800);
      if (await current() !== key) throw new Error(`Button failed: ${label}`);
      const state = await video(key).evaluate(element => ({ time: element.currentTime, paused: element.paused, error: element.error?.message || null }));
      if (state.time < .3 || state.paused || state.error) throw new Error(`Playback failed: ${key} ${JSON.stringify(state)}`);
      if (key !== 'attention') await page.screenshot({ path: path.join(__dirname, `film-${key}.png`) });
    }
    const playDuration = await video('play').evaluate(element => element.duration);
    if (playDuration < 1.5 || playDuration > 1.8) throw new Error(`Unexpected play duration: ${playDuration}`);
    const box = await stage.boundingBox();
    for (const [x, y, expected] of [[.5, .7, 'play'], [.35, .65, 'greet'], [.5, .42, 'greet'], [.35, .25, 'attention']]) {
      await page.touchscreen.tap(box.x + box.width * x, box.y + box.height * y);
      await page.waitForTimeout(300);
      if (await current() !== expected) throw new Error(`Touch ${x},${y} did not select ${expected}`);
    }
    await view.getByRole('button', { name: '击个掌' }).click();
    await page.waitForTimeout(300);
    await video('greet').evaluate(element => { element.currentTime = 2; });
    await page.touchscreen.tap(box.x + box.width * .505, box.y + box.height * .875);
    await page.waitForTimeout(300);
    if (await current() !== 'play') throw new Error('Dropped ball did not start play');
    await page.touchscreen.tap(box.x + box.width * .13, box.y + box.height * .75);
    await page.waitForTimeout(3400);
    const resting = await video('attention').evaluate(element => ({ time: element.currentTime, paused: element.paused }));
    if (await current() !== 'attention' || !resting.paused || resting.time < 3 || resting.time > 3.15) throw new Error(`Bed did not pause at 3 seconds: ${JSON.stringify(resting)}`);
    await page.touchscreen.tap(box.x + box.width * .13, box.y + box.height * .75);
    await page.waitForTimeout(500);
    const resumed = await video('attention').evaluate(element => ({ time: element.currentTime, paused: element.paused }));
    if (resumed.paused || resumed.time < resting.time + .2) throw new Error(`Bed did not resume: ${JSON.stringify(resumed)}`);
    await view.getByRole('button', { name: '击个掌' }).click();
    await view.getByRole('button', { name: '拍拍球' }).click();
    await view.getByRole('button', { name: '歪歪头' }).click();
    await page.waitForTimeout(500);
    const playback = await stage.evaluate(element => Array.from(element.querySelectorAll('video')).map(video => ({ key: video.dataset.clip, paused: video.paused, active: video.classList.contains('is-active') })));
    if (playback.filter(item => !item.paused).map(item => item.key).join() !== 'attention' || playback.filter(item => item.active).map(item => item.key).join() !== 'attention') throw new Error(`Rapid switching failed: ${JSON.stringify(playback)}`);
    await video('attention').evaluate(element => { element.currentTime = element.duration - .15; });
    await page.waitForTimeout(500);
    const ended = await video('attention').evaluate(element => ({ ended: element.ended, paused: element.paused }));
    if (!ended.ended || !ended.paused) throw new Error(`Clip did not stop: ${JSON.stringify(ended)}`);
    await stage.evaluate(() => window.dispatchEvent(new CustomEvent('openai:set_globals', { detail: { globals: { widgetState: { privateContent: { selected: 'play' } } } } })));
    if (await current() !== 'play') throw new Error('State restore failed');
    if (!(await video('play').evaluate(element => element.paused))) throw new Error('Restore unexpectedly played');
    await page.setViewportSize({ width: 320, height: 760 });
    const size = await view.locator('#snowdrop-film').evaluate(element => ({ client: element.clientWidth, scroll: element.scrollWidth, stageWidth: element.querySelector('.snowdrop-stage').getBoundingClientRect().width, stageHeight: element.querySelector('.snowdrop-stage').getBoundingClientRect().height }));
    if (size.scroll > size.client || Math.abs(size.stageWidth - size.stageHeight) > 1) throw new Error(`Mobile layout failed: ${JSON.stringify(size)}`);
    await page.screenshot({ path: path.join(__dirname, 'film-mobile.png') });

    const reduced = await browser.newContext({ viewport: { width: 320, height: 760 }, reducedMotion: 'reduce' });
    const reducedPage = await reduced.newPage();
    reducedPage.on('pageerror', error => errors.push(error.message));
    await reducedPage.route(/^https?:/, route => route.abort());
    await reducedPage.goto(pathToFileURL(path.join(__dirname, 'film-preview.html')).href);
    const reducedView = reducedPage.frameLocator('iframe');
    await reducedPage.waitForTimeout(900);
    const before = await reducedView.locator('video[data-clip="attention"]').evaluate(element => ({ paused: element.paused, time: element.currentTime }));
    if (!before.paused || before.time !== 0) throw new Error(`Reduced motion autoplayed: ${JSON.stringify(before)}`);
    await reducedView.getByRole('button', { name: '击个掌' }).click();
    await reducedPage.waitForTimeout(500);
    const after = await reducedView.locator('video[data-clip="greet"]').evaluate(element => ({ paused: element.paused, time: element.currentTime }));
    if (after.paused || after.time < .15) throw new Error(`Explicit action did not play with reduced motion: ${JSON.stringify(after)}`);
    const unexpected = network.filter(url => url !== 'https://unpkg.com/lucide@1.17.0/dist/umd/lucide.js');
    if (errors.length || unexpected.length) throw new Error(JSON.stringify({ errors, unexpected }));
    console.log(JSON.stringify({ result: 'pass', initial, playDuration, resting, resumed, ended, size, before, after, errors, blockedWrapperRequests: network }));
  } finally {
    await browser.close();
  }
})().catch(error => { console.error(error); process.exitCode = 1; });
