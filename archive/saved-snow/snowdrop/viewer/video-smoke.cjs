const fs = require('node:fs');
const path = require('node:path');
const { execFileSync } = require('node:child_process');
const { chromium } = require('playwright-core');
const { pathToFileURL } = require('node:url');

(async () => {
  const directory = __dirname;
  const template = fs.readFileSync(path.join(directory, 'video-smoke-template.html'), 'utf8');
  const video = fs.readFileSync(path.join(directory, 'attention-balanced.mp4')).toString('base64');
  const fragment = template.replace('__VIDEO_DATA__', `data:video/mp4;base64,${video}`);
  const source = path.join(directory, 'video-smoke-fragment.html');
  const preview = path.join(directory, 'video-smoke-preview.html');
  fs.writeFileSync(source, fragment);
  if (!process.env.SNOWDROP_RENDERER) throw new Error('Set SNOWDROP_RENDERER to the optional historical render.py path.');
  execFileSync(process.env.PYTHON || 'python3', [process.env.SNOWDROP_RENDERER, '--force', source, preview], { stdio: 'inherit' });
  const browser = await chromium.launch({ headless: true });
  try {
    const page = await browser.newPage({ viewport: { width: 736, height: 800 } });
    const errors = [];
    page.on('pageerror', error => errors.push(error.message));
    await page.route(/^https?:/, route => route.abort());
    await page.goto(pathToFileURL(preview).href);
    const view = page.frameLocator('iframe');
    const player = view.locator('video');
    await player.waitFor();
    await page.waitForTimeout(900);
    const first = await player.evaluate(element => ({ time: element.currentTime, paused: element.paused, width: element.videoWidth, height: element.videoHeight, ready: element.readyState, muted: element.muted, codec: element.canPlayType('video/mp4; codecs="avc1.42E01E"'), error: element.error?.message || null }));
    await page.screenshot({ path: path.join(directory, 'video-smoke.png') });
    await page.waitForTimeout(800);
    const second = await player.evaluate(element => element.currentTime);
    if (first.paused || !first.muted || first.width !== 600 || first.height !== 600 || second <= first.time + .4 || first.error || errors.length) throw new Error(JSON.stringify({ first, second, errors }));
    await page.setViewportSize({ width: 320, height: 750 });
    const sizes = await view.locator('#snowdrop-video-smoke').evaluate(element => ({ client: element.clientWidth, scroll: element.scrollWidth }));
    if (sizes.scroll > sizes.client) throw new Error(`Narrow overflow: ${JSON.stringify(sizes)}`);
    console.log(JSON.stringify({ result: 'pass', first, second, sizes, errors, bytes: Buffer.byteLength(fragment) }));
  } finally {
    await browser.close();
  }
})().catch(error => { console.error(error); process.exitCode = 1; });
