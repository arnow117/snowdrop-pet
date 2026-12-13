import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { createRequire } from 'node:module';
import { fileURLToPath, pathToFileURL } from 'node:url';

const require = createRequire(import.meta.url);
const { chromium } = require(process.env.PLAYWRIGHT_CORE || 'playwright-core');
const here = path.dirname(fileURLToPath(import.meta.url));
const player = path.resolve(here, '..');
const projections = JSON.parse(fs.readFileSync(path.resolve(player, '../scene/projections.json'), 'utf8'));

for (const [name, width] of [['companion.html', 960], ['companion-lite.html', 640]]) {
  test(`${name}: real rendered scenes on a touch viewport`, async (t) => {
    const browser = await chromium.launch({ headless: true });
    t.after(() => browser.close());
    const context = await browser.newContext({
      viewport: { width: 390, height: 844 },
      hasTouch: true,
      isMobile: true,
      deviceScaleFactor: 1,
    });
    const page = await context.newPage();
    const external = [];
    const failures = [];
    page.on('request', (request) => {
      if (!request.url().startsWith('file:') && !request.url().startsWith('data:')) external.push(request.url());
    });
    page.on('pageerror', (error) => failures.push(String(error)));
    await page.goto(pathToFileURL(path.join(player, name)).href);
    await page.waitForFunction(() => window.Snowdrop?.getState().ready, null, { timeout: 60000 });
    assert.equal(await page.evaluate(() => JSON.parse(document.getElementById('snowdrop-assets').textContent).width), width);
    assert.equal((await page.evaluate(() => window.Snowdrop.getState())).muted, true);

    async function state() { return page.evaluate(() => window.Snowdrop.getState()); }
    async function command(action, value) { return page.evaluate(([a, v]) => window.Snowdrop.command(a, v), [action, value]); }
    async function tap(x, y) {
      const box = await page.locator('#snowdrop-stage').boundingBox();
      await page.touchscreen.tap(box.x + x * box.width, box.y + y * box.height);
    }
    async function setView(index) {
      await command('wake');
      await command('look', 0);
      await command('look', index - 12);
      assert.equal((await state()).frame, String(index).padStart(2, '0'));
    }

    await command('quiet', true);
    for (let index = 0; index < 25; index += 1) {
      const key = String(index).padStart(2, '0');
      const bellX = index <= 12 ? 0.734 + index * 0.027 / 12 : 0.761 + (index - 12) * 0.017 / 12;
      const bedX = index <= 12 ? 0.183 - index * 0.018 / 12 : 0.165 - (index - 12) * 0.002 / 12;
      await setView(index);
      await tap(bellX, 0.19);
      assert.ok((await state()).program, `${key}: chime tap starts visible animation while muted`);
      await setView(index);
      await tap(bedX, 0.83);
      assert.equal((await state()).mode, 'sleep', `${key}: nest tap starts sleep`);
      await setView(index);
      await tap(...projections[key]);
      assert.equal((await state()).mode, 'play', `${key}: projected ball tap starts play`);
    }
    await setView(12);
    await tap(0.39, 0.30);
    assert.equal((await state()).mode, 'greet', 'ear tap greets');
    await setView(12);
    await tap(0.5, 0.43);
    assert.equal((await state()).mode, 'greet', 'face tap greets');

    await setView(12);
    const rollFrames = await page.evaluate(async () => {
      window.Snowdrop.command('play');
      const found = [];
      const until = performance.now() + 2200;
      while (performance.now() < until) {
        const key = window.Snowdrop.getState().frame;
        if (key.startsWith('roll:') && found.at(-1) !== key) found.push(key);
        await new Promise((resolve) => setTimeout(resolve, 20));
      }
      return found;
    });
    assert.deepEqual(rollFrames.slice(0, 8), Array.from({ length: 8 }, (_, i) => `roll:${i}`));
    assert.ok(rollFrames.includes('roll:0') && rollFrames.at(-1) === 'roll:0');

    const greeting = await page.evaluate(async () => {
      window.Snowdrop.command('greet');
      const frames = [];
      const until = performance.now() + 3200;
      while (performance.now() < until) {
        const key = window.Snowdrop.getState().frame;
        if (frames.at(-1) !== key) frames.push(key);
        await new Promise((resolve) => setTimeout(resolve, 20));
      }
      return frames;
    });
    assert.ok(greeting.includes('hello:11') && greeting.includes('wish'));
    assert.ok(greeting.indexOf('hello:11') < greeting.indexOf('wish'));

    await tap(0.17, 0.83);
    await page.waitForFunction(() => window.Snowdrop.getState().frame === 'sleep');
    await tap(...projections.sleep);
    assert.equal((await state()).mode, 'wake');
    await page.waitForFunction(() => window.Snowdrop.getState().mode === 'idle');
    await command('chime');
    await page.waitForFunction(() => window.Snowdrop.getState().frame.startsWith('chime:'));
    assert.equal((await state()).muted, true);
    assert.equal(await page.locator('#snowdrop-quiet').getAttribute('aria-pressed'), 'true');
    await command('quiet', false);
    assert.equal(await page.locator('#snowdrop-quiet').getAttribute('aria-pressed'), 'false');

    async function assertDrawn(label) {
      await page.waitForTimeout(100);
      const alpha = await page.locator('#snowdrop-canvas').evaluate((canvas) =>
        canvas.getContext('2d').getImageData(Math.floor(canvas.width / 2), Math.floor(canvas.height / 2), 1, 1).data[3],
      );
      assert.ok(alpha > 0, `${label}: canvas remains painted`);
    }
    await setView(24);
    for (const [w, h] of [[320, 560], [480, 480], [960, 720], [480, 480]]) {
      await page.setViewportSize({ width: w, height: h });
      await page.evaluate(() => { window.dispatchEvent(new Event('resize')); window.dispatchEvent(new Event('resize')); });
      await assertDrawn(`side view ${w}x${h}`);
    }
    await command('sleep');
    await page.waitForFunction(() => window.Snowdrop.getState().frame === 'sleep');
    await page.setViewportSize({ width: 320, height: 560 });
    await page.setViewportSize({ width: 480, height: 480 });
    await assertDrawn('sleep after consecutive resizes');
    await command('quiet', true);
    await page.evaluate(() => { window.dispatchEvent(new Event('resize')); window.dispatchEvent(new Event('resize')); });
    await assertDrawn('quiet mode after repeated same-size resizes');
    assert.deepEqual(external, []);
    assert.deepEqual(failures, []);
  });
}
