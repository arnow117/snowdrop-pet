#!/usr/bin/env node

/**
 * End to end check of the built player.
 *
 * The check builds a player from the synthetic fixture scene, drives it in
 * a real browser and asserts the behaviour the desk pet promises: the
 * public command contract, the touch targets, the keyboard, the chrome
 * that fades away, the clean mode, the offline promise, the narrow
 * layouts and the reduced motion path.
 *
 *   node test/e2e.check.js
 */

import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { createRequire } from 'node:module';
import { fileURLToPath } from 'node:url';

import { makeScene } from './fixtures/make-scene.js';

const require = createRequire(import.meta.url);
const HERE = path.dirname(fileURLToPath(import.meta.url));
const build = require('../build.cjs');

const PLAYWRIGHT_CORE =
  process.env.PLAYWRIGHT_CORE || 'playwright-core';

const { chromium } = require(PLAYWRIGHT_CORE);

/** The fixture frames carry their identity in a row of black and white blocks. */
const SIGNATURE_BITS = 6;
const SIGNATURE_BLOCK = 3;

async function canvasSignature(page) {
  return page.evaluate(
    ({ bits, block }) => {
      const canvas = document.getElementById('snowdrop-canvas');
      const assets = JSON.parse(document.getElementById('snowdrop-assets').textContent);
      const context = canvas.getContext('2d');
      const scale = canvas.width / assets.width;
      let value = 0;
      for (let bit = 0; bit < bits; bit += 1) {
        const x = Math.floor((bit * block + block / 2) * scale);
        const y = Math.floor(2 * scale);
        const data = context.getImageData(x, y, 1, 1).data;
        value = (value << 1) | (data[0] > 128 ? 1 : 0);
      }
      return value;
    },
    { bits: SIGNATURE_BITS, block: SIGNATURE_BLOCK },
  );
}

async function stagePoint(page, nx, ny) {
  return page.evaluate(
    ([x, y]) => {
      const rect = document.getElementById('snowdrop-stage').getBoundingClientRect();
      return { x: rect.left + x * rect.width, y: rect.top + y * rect.height };
    },
    [nx, ny],
  );
}

async function tap(page, nx, ny) {
  const point = await stagePoint(page, nx, ny);
  await page.mouse.click(point.x, point.y);
  await page.waitForTimeout(120);
}

async function readState(page) {
  return page.evaluate(() => window.Snowdrop.getState());
}

test('the player behaves in a real browser', async (t) => {
  const scene = makeScene(path.join(HERE, 'snowdrop-e2e-scene-'));
  const output = path.join(HERE, 'snowdrop-e2e-player.html');
  build.build({ scene, out: output, width: 240, quality: 70, check: false });

  const browser = await chromium.launch({ headless: true });
  const context = await browser.newContext({ viewport: { width: 1024, height: 768 } });
  const page = await context.newPage();

  const requests = [];
  const failures = [];
  page.on('request', (request) => requests.push(request.url()));
  page.on('pageerror', (error) => failures.push(String(error)));
  await page.addInitScript(() => {
    window.__oscillatorStarts = 0;
    class AudioMock {
      constructor() { this.state = 'suspended'; this.currentTime = 0; this.destination = {}; }
      resume() { this.state = 'running'; return Promise.resolve(); }
      close() { return Promise.resolve(); }
      createGain() {
        return { gain: { value: 0, setValueAtTime() {}, exponentialRampToValueAtTime() {} }, connect() {}, disconnect() {} };
      }
      createOscillator() {
        return { frequency: { setValueAtTime() {} }, connect() {}, disconnect() {}, start() { window.__oscillatorStarts += 1; }, stop() {} };
      }
    }
    window.AudioContext = AudioMock;
    window.__rafCount = 0;
    const original = window.requestAnimationFrame.bind(window);
    window.requestAnimationFrame = (callback) =>
      original((time) => {
        window.__rafCount += 1;
        callback(time);
      });
  });

  await page.goto(`file://${output}`);
  await page.waitForFunction(() => window.Snowdrop && window.Snowdrop.getState().ready);

  await t.test('the document never reaches the network', async () => {
    const external = requests.filter((url) => !url.startsWith('file:') && !url.startsWith('data:'));
    assert.deepEqual(external, []);
  });

  await t.test('the public contract answers and rejects', async () => {
    const state = await readState(page);
    assert.equal(state.mode, 'idle');
    assert.equal(state.angle, 0);
    assert.equal(state.muted, true);
    assert.equal(state.quiet, false);
    assert.equal(state.ready, true);
    assert.deepEqual(state.actions, [
      'look',
      'greet',
      'play',
      'sleep',
      'wake',
      'chime',
      'quiet',
      'mute',
    ]);

    const results = await page.evaluate(() => ({
      good: window.Snowdrop.command('look', 5),
      tooLarge: window.Snowdrop.command('look', 99),
      unknown: window.Snowdrop.command('dance'),
      badType: window.Snowdrop.command('quiet', 'yes'),
    }));
    assert.deepEqual(results, { good: true, tooLarge: false, unknown: false, badType: false });

    const after = await readState(page);
    assert.equal(after.angle, 5, 'a rejected command leaves the angle alone');
    assert.equal(after.quiet, false);
  });

  await t.test('the canvas shows the rendered view of the current angle', async () => {
    const signatures = JSON.parse(
      fs.readFileSync(path.join(scene, 'signatures.json'), 'utf8'),
    );

    await page.evaluate(() => window.Snowdrop.command('look', 0));
    await page.waitForTimeout(150);
    assert.equal(await canvasSignature(page), signatures['12'], 'the front view');

    await page.evaluate(() => window.Snowdrop.command('look', -12));
    await page.waitForTimeout(150);
    assert.equal(await canvasSignature(page), signatures['00'], 'the left view');

    await page.evaluate(() => window.Snowdrop.command('look', 12));
    await page.waitForTimeout(150);
    assert.equal(await canvasSignature(page), signatures['24'], 'the right view');

    await page.evaluate(() => window.Snowdrop.command('sleep'));
    await page.waitForTimeout(1900);
    assert.equal(await canvasSignature(page), signatures.sleep, 'the sleeping pose');
    await page.evaluate(() => window.Snowdrop.command('wake'));
    await page.waitForFunction(() => window.Snowdrop.getState().mode === 'idle');
  });

  await t.test('the keyboard drives the same state as the touch', async () => {
    await page.evaluate(() => window.Snowdrop.command('look', 0));
    await page.keyboard.press('ArrowRight');
    await page.keyboard.press('ArrowRight');
    assert.equal((await readState(page)).angle, 2);
    await page.keyboard.press('Home');
    assert.equal((await readState(page)).angle, 0);

    await page.keyboard.press('s');
    await page.waitForTimeout(80);
    assert.equal((await readState(page)).mode, 'sleep');
    await page.keyboard.press('w');
    await page.waitForFunction(() => window.Snowdrop.getState().mode === 'idle');

    await page.keyboard.press('m');
    assert.equal((await readState(page)).muted, false);
    await page.keyboard.press('m');
    assert.equal((await readState(page)).muted, true);
  });

  await t.test('the touch targets follow the pet', async () => {
    await tap(page, 0.5, 0.5);
    assert.equal((await readState(page)).mode, 'greet', 'the head greets');

    await page.waitForFunction(() => window.Snowdrop.getState().mode === 'idle', null, { timeout: 6000 });
    assert.equal((await readState(page)).mode, 'idle', 'the greeting settles again');

    await tap(page, 0.5, 0.69);
    assert.equal((await readState(page)).mode, 'play', 'the ball plays');

    await page.waitForTimeout(3000);
    await tap(page, 0.17, 0.82);
    assert.equal((await readState(page)).mode, 'sleep', 'the nest sleeps');

    await tap(page, 0.17, 0.82);
    assert.equal((await readState(page)).mode, 'wake', 'the nest starts waking');
    await page.waitForFunction(() => window.Snowdrop.getState().mode === 'idle');
  });

  await t.test('a drag turns the pet and does not fire a tap', async () => {
    const from = await stagePoint(page, 0.3, 0.5);
    const to = await stagePoint(page, 0.7, 0.5);
    await page.mouse.move(from.x, from.y);
    await page.mouse.down();
    await page.mouse.move(to.x, to.y, { steps: 8 });
    await page.mouse.up();
    await page.waitForTimeout(120);

    const state = await readState(page);
    assert.equal(state.mode, 'idle', 'the drag must not be read as a tap');
    assert.ok(state.angle > 0, `the drag should turn the pet, angle is ${state.angle}`);
  });

  await t.test('rapid triggers do not stack', async () => {
    await page.evaluate(() => {
      for (let index = 0; index < 5; index += 1) window.Snowdrop.command('greet');
    });
    const state = await readState(page);
    assert.equal(state.mode, 'greet');
    assert.ok(state.program, 'one program runs, not five');
    await page.waitForFunction(() => window.Snowdrop.getState().mode === 'idle', null, { timeout: 7000 });
    assert.equal((await readState(page)).mode, 'idle', 'the pet settles once');
  });

  await t.test('real frame sequences reach the intended poses and return', async () => {
    await page.evaluate(() => window.Snowdrop.command('look', 0));
    async function record(action, duration) {
      return page.evaluate(async ({ action, duration }) => {
        window.Snowdrop.command(action);
        const frames = [];
        const until = performance.now() + duration;
        while (performance.now() < until) {
          const key = window.Snowdrop.getState().frame;
          if (frames[frames.length - 1] !== key) frames.push(key);
          await new Promise((resolve) => setTimeout(resolve, 20));
        }
        return frames;
      }, { action, duration });
    }
    const greeting = await record('greet', 3300);
    assert.ok(greeting.includes('wish'), `greeting reaches wish: ${greeting}`);
    assert.ok(greeting.indexOf('hello:11') < greeting.indexOf('wish'));
    assert.equal(greeting.at(-1), '12');
    const play = await record('play', 1800);
    const forward = ['hello:0', 'hello:1', 'hello:2', 'hello:3', 'hello:4', 'hello:5'];
    const back = ['hello:5', 'hello:4', 'hello:3', 'hello:2', 'hello:1', 'hello:0'];
    const seen = play.filter((frame) => frame.startsWith('hello:'));
    assert.deepEqual(seen, [...forward, ...back.slice(1)]);
    assert.equal(play.at(-1), '12');
  });

  await t.test('sound commands, mute switches and silent chime animation share the command path', async () => {
    await page.evaluate(() => { window.__oscillatorStarts = 0; window.Snowdrop.command('chime'); });
    await page.waitForTimeout(180);
    assert.match((await readState(page)).frame, /^chime:/);
    assert.equal(await page.evaluate(() => window.__oscillatorStarts), 0);
    await page.evaluate(() => window.Snowdrop.command('mute', false));
    await page.evaluate(() => window.Snowdrop.command('chime'));
    const afterCommand = await page.evaluate(() => window.__oscillatorStarts);
    assert.ok(afterCommand >= 3);
    await page.keyboard.press('c');
    assert.ok((await page.evaluate(() => window.__oscillatorStarts)) > afterCommand);
    await page.evaluate(() => { window.Snowdrop.command('greet'); });
    await page.waitForTimeout(250);
    const [before, after] = await page.evaluate(() => {
      const before = window.Snowdrop.getState().frame;
      window.Snowdrop.command('mute', true);
      window.Snowdrop.command('quiet', true);
      return [before, window.Snowdrop.getState().frame];
    });
    assert.equal(after, before);
    assert.equal(await page.locator('#snowdrop-sound').getAttribute('aria-pressed'), 'false');
    assert.equal(await page.locator('#snowdrop-quiet').getAttribute('aria-pressed'), 'true');
    await page.evaluate(() => window.Snowdrop.command('quiet', false));
    await page.waitForFunction(() => window.Snowdrop.getState().mode === 'idle');
  });

  await t.test('sleep from a side view turns to front and can reverse while falling asleep', async () => {
    await page.evaluate(() => { window.Snowdrop.command('look', 4); window.Snowdrop.command('sleep'); });
    assert.equal((await readState(page)).frame, '16');
    await page.waitForFunction(() => window.Snowdrop.getState().frame.startsWith('nap:'));
    const before = await readState(page);
    await tap(page, 0.5, 0.5);
    const after = await readState(page);
    assert.equal(after.mode, 'wake');
    assert.notEqual(before.frame, 'sleep');
    await page.waitForFunction(() => window.Snowdrop.getState().mode === 'idle');
    assert.equal((await readState(page)).frame, '16');
  });

  await t.test('cached page restoration retains input and background commands', async () => {
    await page.evaluate(() => {
      window.dispatchEvent(new PageTransitionEvent('pagehide', { persisted: true }));
      window.Snowdrop.command('look', 0);
      window.Snowdrop.command('greet');
    });
    await page.waitForTimeout(250);
    await page.evaluate(() => window.dispatchEvent(new PageTransitionEvent('pageshow', { persisted: true })));
    await page.waitForTimeout(150);
    const state = await readState(page);
    assert.equal(state.mode, 'greet');
    assert.ok(state.frame);
    await page.keyboard.press('Home');
    assert.equal((await readState(page)).mode, 'idle');
    await tap(page, 0.37, 0.28);
    assert.equal((await readState(page)).mode, 'greet', 'ear remains interactive');
    await page.waitForFunction(() => window.Snowdrop.getState().mode === 'idle');
  });

  await t.test('the chrome fades away and comes back', async () => {
    await page.mouse.move(200, 200);
    await page.waitForTimeout(100);
    let hidden = await page.evaluate(() =>
      document.getElementById('snowdrop-chrome').classList.contains('is-hidden'),
    );
    assert.equal(hidden, false, 'the chrome is visible while the user is around');

    await page.waitForTimeout(6600);
    hidden = await page.evaluate(() =>
      document.getElementById('snowdrop-chrome').classList.contains('is-hidden'),
    );
    assert.equal(hidden, true, 'the chrome fades after a quiet spell');

    await page.mouse.move(320, 260);
    await page.waitForTimeout(150);
    hidden = await page.evaluate(() =>
      document.getElementById('snowdrop-chrome').classList.contains('is-hidden'),
    );
    assert.equal(hidden, false, 'a move brings the chrome back');
  });

  await t.test('the clean mode keeps the screen clear and can be left', async () => {
    await page.evaluate(() => window.Snowdrop.command('quiet', true));
    await page.waitForTimeout(150);
    let hidden = await page.evaluate(() =>
      document.getElementById('snowdrop-chrome').classList.contains('is-hidden'),
    );
    assert.equal(hidden, true, 'the clean mode hides the chrome');

    await page.mouse.move(420, 300);
    await page.waitForTimeout(200);
    hidden = await page.evaluate(() =>
      document.getElementById('snowdrop-chrome').classList.contains('is-hidden'),
    );
    assert.equal(hidden, true, 'the clean mode never brings the chrome back on its own');

    await page.keyboard.press('q');
    await page.waitForTimeout(200);
    hidden = await page.evaluate(() =>
      document.getElementById('snowdrop-chrome').classList.contains('is-hidden'),
    );
    assert.equal(hidden, false, 'the keyboard leaves the clean mode');
    assert.equal((await readState(page)).quiet, false);
  });

  await t.test('the page pauses while it is hidden', async () => {
    const before = await page.evaluate(() => {
      Object.defineProperty(document, 'visibilityState', {
        configurable: true,
        get: () => 'hidden',
      });
      Object.defineProperty(document, 'hidden', { configurable: true, get: () => true });
      document.dispatchEvent(new Event('visibilitychange'));
      return window.__rafCount;
    });
    await page.waitForTimeout(400);
    const during = await page.evaluate(() => window.__rafCount);
    assert.equal(during, before, 'the render loop stops while the page is hidden');

    await page.evaluate(() => {
      Object.defineProperty(document, 'visibilityState', {
        configurable: true,
        get: () => 'visible',
      });
      Object.defineProperty(document, 'hidden', { configurable: true, get: () => false });
      document.dispatchEvent(new Event('visibilitychange'));
    });
    await page.waitForTimeout(300);
    const after = await page.evaluate(() => window.__rafCount);
    assert.ok(after > during, 'the render loop continues when the page comes back');
  });

  await t.test('the layout fits every shape without cropping', async () => {
    for (const [width, height] of [
      [320, 568],
      [375, 812],
      [768, 1024],
      [800, 800],
      [1024, 768],
      [1440, 900],
    ]) {
      await page.setViewportSize({ width, height });
      await page.waitForTimeout(180);
      const layout = await page.evaluate(() => {
        const stage = document.getElementById('snowdrop-stage');
        const canvas = document.getElementById('snowdrop-canvas');
        const rect = stage.getBoundingClientRect();
        return {
          ratio: rect.width / rect.height,
          width: rect.width,
          height: rect.height,
          innerWidth: window.innerWidth,
          innerHeight: window.innerHeight,
          scrollWidth: document.documentElement.scrollWidth,
          canvasWidth: canvas.getBoundingClientRect().width,
        };
      });
      assert.ok(
        Math.abs(layout.ratio - 4 / 3) < 0.02,
        `${width}x${height}: the stage keeps the 4:3 shape, got ${layout.ratio}`,
      );
      assert.ok(layout.width <= layout.innerWidth + 1, `${width}x${height}: the stage fits the width`);
      assert.ok(layout.height <= layout.innerHeight + 1, `${width}x${height}: the stage fits the height`);
      assert.ok(
        layout.scrollWidth <= layout.innerWidth + 1,
        `${width}x${height}: the page does not scroll sideways`,
      );
      assert.ok(layout.width > 0 && layout.canvasWidth > 0, `${width}x${height}: the canvas is visible`);
    }
  });

  await t.test('the reduced motion path jumps to the pose and holds it', async () => {
    await page.setViewportSize({ width: 1024, height: 768 });
    await page.emulateMedia({ reducedMotion: 'reduce' });
    await page.evaluate(() => window.Snowdrop.command('greet'));
    await page.waitForTimeout(150);

    const state = await readState(page);
    assert.equal(state.reducedMotion, true);
    assert.equal(state.frame, 'wish', 'the last frame of the sequence is shown at once');

    await page.waitForTimeout(1200);
    assert.equal((await readState(page)).frame, 'wish', 'the pose is held, not snapped back');
    await page.emulateMedia({ reducedMotion: 'no-preference' });
  });

  await t.test('nothing threw along the way', async () => {
    assert.deepEqual(failures, []);
  });

  await browser.close();
  fs.rmSync(scene, { recursive: true, force: true });
  fs.rmSync(output, { force: true });
});
