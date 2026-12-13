'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { build } = require('../build.cjs');
const { chromium } = require(process.env.PLAYWRIGHT_CORE || 'playwright-core');

const HERE = path.resolve(__dirname, '..');
const SCENE = path.resolve(HERE, '../portrait');

test('real offline square player', async (t) => {
  const temp = fs.mkdtempSync(path.join(__dirname, 'fixture-'));
  let browser;
  t.after(async () => {
    if (browser) await browser.close();
    fs.rmSync(temp, { recursive: true, force: true });
  });
  const output = path.join(temp, 'test.html');
  const report = build({ scene: SCENE, out: output });
  assert.deepEqual(report.missing, []);
  const html = fs.readFileSync(output, 'utf8');
  assert.equal((html.match(/data:video\/mp4;base64,/g) || []).length, 3);
  assert.ok(!html.includes('https://') && !html.includes('http://'));

  browser = await chromium.launch({ headless: true });
  const context = await browser.newContext({ viewport: { width: 320, height: 320 } });
  const page = await context.newPage();
  const external = [];
  const errors = [];
  page.on('request', (req) => { if (!req.url().startsWith('file:') && !req.url().startsWith('data:')) external.push(req.url()); });
  page.on('pageerror', (error) => errors.push(error.message));
  await page.addInitScript(() => {
    window.__strikes = 0;
    class AudioMock {
      constructor() { this.state = 'running'; this.currentTime = 0; this.destination = {}; }
      createGain() { return { gain: { setValueAtTime() {}, exponentialRampToValueAtTime() {} }, connect() {}, disconnect() {} }; }
      createOscillator() { return { frequency: { setValueAtTime() {} }, connect() {}, disconnect() {}, start() { window.__strikes += 1; }, stop() {} }; }
    }
    window.AudioContext = AudioMock;
  });
  await page.goto(`file://${output}`);
  await page.waitForFunction(() => window.Snowdrop && window.Snowdrop.getState().clip === 'attention');
  const hintBox = await page.locator('#hint').boundingBox();
  assert.ok(hintBox.x >= 0 && hintBox.x + hintBox.width <= 320);
  assert.equal((await page.evaluate(() => window.Snowdrop.getState())).muted, true);
  assert.equal(await page.evaluate(() => window.Snowdrop.command('look', 1)), false);
  assert.equal(await page.evaluate(() => window.Snowdrop.command('mute', 'yes')), false);

  async function tap(x, y) {
    const r = await page.locator('#stage').boundingBox();
    await page.mouse.click(r.x + r.width * x, r.y + r.height * y);
  }
  await tap(0.5, 0.5);
  assert.equal(await page.locator('#hint').evaluate((el) => el.classList.contains('hidden')), true);
  await page.waitForFunction(() => window.Snowdrop.getState().clip === 'greet');
  await tap(0.5, 0.69);
  await page.waitForFunction(() => window.Snowdrop.getState().clip === 'play');
  await tap(0.33, 0.35);
  await page.waitForFunction(() => window.Snowdrop.getState().clip === 'attention');
  await tap(0.15, 0.76);
  await page.waitForFunction(() => window.Snowdrop.getState().clip === 'falling');
  await page.waitForFunction(() => window.Snowdrop.getState().mode === 'sleep' && window.Snowdrop.getState().resting, null, { timeout: 8000 });
  assert.equal(await page.locator('#sleep-frame').evaluate((el) => el.classList.contains('active')), true);
  await tap(0.5, 0.69);
  await page.waitForFunction(() => window.Snowdrop.getState().clip === 'waking');
  const wakingTime = await page.locator('video.active').evaluate((video) => video.currentTime);
  assert.ok(wakingTime >= 3 && wakingTime < 4, `wake starts at the still: ${wakingTime}`);
  await page.waitForFunction(() => window.Snowdrop.getState().clip === 'idle', null, { timeout: 10000 });
  const idleTime = await page.locator('video.active').evaluate((video) => video.currentTime);
  assert.ok(idleTime >= 4.35 && idleTime < 5.9, `idle starts in quiet tail: ${idleTime}`);
  await page.waitForFunction(() => window.Snowdrop.getState().resting, null, { timeout: 5000 });

  await tap(0.79, 0.21);
  assert.equal(await page.evaluate(() => window.__strikes), 0);
  await page.waitForFunction(() => window.Snowdrop.getState().clip === 'attention');
  await page.evaluate(() => window.Snowdrop.command('mute', false));
  await page.keyboard.press('c');
  assert.equal(await page.evaluate(() => window.__strikes), 3);
  await page.evaluate(() => window.Snowdrop.command('quiet', true));
  assert.equal(await page.locator('#quiet').getAttribute('aria-pressed'), 'true');
  const r = await page.locator('#stage').boundingBox();
  await page.mouse.move(r.x + r.width * 0.5, r.y + r.height * 0.45);
  await page.mouse.down();
  await page.waitForTimeout(720);
  await page.mouse.up();
  assert.equal((await page.evaluate(() => window.Snowdrop.getState())).quiet, false);

  await page.evaluate(() => {
    window.dispatchEvent(new PageTransitionEvent('pagehide', { persisted: true }));
    window.Snowdrop.command('play');
  });
  assert.equal((await page.evaluate(() => window.Snowdrop.getState())).paused, true);
  await page.evaluate(() => window.dispatchEvent(new PageTransitionEvent('pageshow', { persisted: true })));
  await page.waitForFunction(() => window.Snowdrop.getState().clip === 'play');
  await page.keyboard.press('g');
  await page.waitForFunction(() => window.Snowdrop.getState().clip === 'greet');

  for (const [width, height] of [[320, 568], [375, 812], [720, 720], [768, 1024], [800, 800], [1024, 768], [1440, 900]]) {
    await page.setViewportSize({ width, height });
    const box = await page.locator('#stage').boundingBox();
    assert.ok(Math.abs(box.width - box.height) < 1);
    assert.ok(box.width <= width && box.height <= height);
  }
  async function seekClip(name, time) {
    await page.evaluate((action) => window.Snowdrop.command(action), name);
    await page.waitForFunction((clip) => window.Snowdrop.getState().clip === clip && !window.Snowdrop.getState().pending, name);
    await page.locator('video.active').evaluate((video, time) => new Promise((resolve) => {
      video.pause();
      video.addEventListener('seeked', resolve, { once: true });
      video.currentTime = time;
    }), time);
  }
  await seekClip('greet', 2);
  await tap(0.505, 0.875);
  assert.equal((await page.evaluate(() => window.Snowdrop.getState())).mode, 'play', 'ground ball starts play');
  await seekClip('attention', 2.5);
  await tap(0.6, 0.72);
  assert.equal((await page.evaluate(() => window.Snowdrop.getState())).mode, 'play', 'tilted ball starts play');
  assert.deepEqual(external, []);
  assert.deepEqual(errors, []);

  const trimmedScene = path.join(temp, 'trimmed');
  fs.mkdirSync(trimmedScene);
  fs.copyFileSync(path.join(SCENE, 'attention.mp4'), path.join(trimmedScene, 'attention.mp4'));
  const trimmed = path.join(temp, 'trimmed.html');
  const trimmedReport = build({ scene: trimmedScene, out: trimmed });
  assert.deepEqual(trimmedReport.missing, ['greet', 'play', 'nap']);
  const trimmedPage = await context.newPage();
  await trimmedPage.goto(`file://${trimmed}`);
  await trimmedPage.waitForFunction(() => window.Snowdrop.getState().clip === 'attention');
  assert.equal(await trimmedPage.evaluate(() => window.Snowdrop.command('play')), false);
  assert.match(await trimmedPage.locator('#notice').textContent(), /暂未提供/);
  assert.equal(await trimmedPage.evaluate(() => window.Snowdrop.command('sleep')), false);

  const brokenScene = path.join(temp, 'broken');
  fs.mkdirSync(brokenScene);
  fs.writeFileSync(path.join(brokenScene, 'attention.mp4'), 'invalid');
  const broken = path.join(temp, 'broken.html');
  build({ scene: brokenScene, poster: path.join(SCENE, 'nap.png'), out: broken });
  const brokenPage = await context.newPage();
  await brokenPage.goto(`file://${broken}`);
  await brokenPage.waitForFunction(() => document.getElementById('notice').textContent.includes('无法播放'));
});
