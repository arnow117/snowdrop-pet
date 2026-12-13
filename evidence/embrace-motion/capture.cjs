const fs = require('node:fs');
const path = require('node:path');
const crypto = require('node:crypto');
const { pathToFileURL } = require('node:url');
const {
  chromium,
  executablePath,
} = require('../../archive/saved-snow/realtime/qa/browser.cjs');

const root = __dirname;
const client = path.resolve(root, '../../embrace/client/index.html');
const target = path.join(root, process.env.SNOW_CAPTURE_NAME || 'pilot');
const captureFrames = process.env.SNOW_CAPTURE_FRAMES === '1';
const size = 512;
const fps = 25;

async function main() {
  fs.mkdirSync(target, { recursive: true });
  const digest = crypto.createHash('sha256').update(fs.readFileSync(client)).digest('hex');
  const browser = await chromium.launch({
    executablePath,
    headless: true,
    args: ['--enable-unsafe-swiftshader', '--no-first-run'],
  });
  const results = {
    hash: digest,
    client,
    viewport: [size, size],
    fps,
    simulatedClock: true,
    shots: [],
    pointerSamples: [],
    warnings: [],
    networkRequests: [],
  };

  try {
    const context = await browser.newContext({
      viewport: { width: size, height: size },
      deviceScaleFactor: 1,
      hasTouch: true,
    });
    const page = await context.newPage();
    page.on('pageerror', error => results.warnings.push({ type: 'pageerror', text: error.stack }));
    page.on('console', message => {
      if (message.type() === 'error' || message.type() === 'warning') {
        results.warnings.push({ type: message.type(), text: message.text() });
      }
    });
    await page.route(/^https?:/, async route => {
      results.networkRequests.push(route.request().url());
      await route.abort();
    });
    await page.clock.install();
    await page.goto(pathToFileURL(client).href, { waitUntil: 'load', timeout: 30000 });
    await page.clock.pauseAt(new Date(Date.now() + 100));
    await page.clock.runFor(400);
    let frame = 0;
    let activeVideo = captureFrames;
    let elapsedMs = 0;
    const snapshot = async label => {
      const state = await page.evaluate(() => window.__snow?.snapshot?.() ?? null);
      results.shots.push({ label, elapsedMs, state });
      await page.screenshot({ path: path.join(target, label + '.png') });
      if (!state) throw new Error('snapshot unavailable');
      return state;
    };
    const advance = async milliseconds => {
      const count = Math.max(1, Math.round(milliseconds * fps / 1000));
      for (let index = 0; index < count; index++) {
        await page.clock.runFor(1000 / fps);
        elapsedMs += 1000 / fps;
        if (activeVideo) {
          await page.screenshot({
            path: path.join(target, 'frame-' + String(frame++).padStart(5, '0') + '.png'),
          });
        }
      }
    };
    const move = async (x, y) => page.mouse.move(x * size, y * size);
    const location = state => [state.ball.x, state.ball.y];
    const takeAtBall = async () => {
      const state = await page.evaluate(() => window.__snow.snapshot());
      const [x, y] = location(state);
      await move(x, y);
      await page.mouse.down();
      return state;
    };
    const drag = async (x0, y0, x1, y1, milliseconds) => {
      const count = Math.max(1, Math.round(milliseconds * fps / 1000));
      for (let index = 1; index <= count; index++) {
        const t = index / count;
        const eased = t * t * (3 - 2 * t);
        const pointerX = x0 + (x1 - x0) * eased;
        const pointerY = y0 + (y1 - y0) * eased;
        await move(pointerX, pointerY);
        await advance(1000 / fps);
        const state = await page.evaluate(() => window.__snow.snapshot());
        results.pointerSamples.push({ elapsedMs, pointer: [pointerX, pointerY], state });
      }
    };

    await advance(400);
    await snapshot('idle');
    await move(0.51, 0.47);
    await page.mouse.down();
    await page.mouse.up();
    await advance(400);
    await snapshot('pat');
    await advance(200);

    let state = await takeAtBall();
    let [x, y] = location(state);
    await drag(x, y, 0.28, 0.72, 240);
    await snapshot('take-left');
    await drag(0.28, 0.72, 0.74, 0.82, 280);
    await snapshot('reverse-right');
    await page.mouse.up();
    await advance(800);
    await snapshot('after-drop');

    state = await takeAtBall();
    [x, y] = location(state);
    await drag(x, y, 0.50, 0.86, 320);
    await page.mouse.up();
    await advance(520);
    await snapshot('reach-or-lift');
    state = await takeAtBall();
    [x, y] = location(state);
    await drag(x, y, 0.73, 0.72, 200);
    await snapshot('interrupted');
    await page.mouse.up();
    await advance(800);
    await snapshot('second-drop');

    state = await takeAtBall();
    [x, y] = location(state);
    await drag(x, y, 0.50, 0.86, 320);
    await page.mouse.up();
    await advance(1200);
    await snapshot('held-again');
    let sawTilt = false;
    let sawReturn = false;
    for (let frame = 0; frame < 280; frame++) {
      await advance(1000 / fps);
      const current = await page.evaluate(() => window.__snow.snapshot());
      if (!sawTilt && current.state === 'hold' && Math.abs(current.tilt) > 0.10) {
        sawTilt = true;
        await snapshot('guard');
      }
      if (sawTilt && current.state === 'hold' && Math.abs(current.tilt) < 0.005) {
        sawReturn = true;
        await snapshot('guard-return');
        break;
      }
    }
    results.sawGuard = sawTilt;
    results.sawGuardReturn = sawReturn;
    await advance(480);
    activeVideo = false;
    const touch = await context.newCDPSession(page);
    const beforeTouch = await page.evaluate(() => window.__snow.snapshot());
    const point = {
      x: beforeTouch.ball.x * size,
      y: beforeTouch.ball.y * size,
      id: 1,
      radiusX: 3,
      radiusY: 3,
      force: 1,
    };
    await touch.send('Input.dispatchTouchEvent', { type: 'touchStart', touchPoints: [point] });
    await touch.send('Input.dispatchTouchEvent', {
      type: 'touchMove',
      touchPoints: [{ ...point, x: point.x - 45, y: point.y + 35 }],
    });
    await advance(80);
    await snapshot('touch-drag');
    await touch.send('Input.dispatchTouchEvent', { type: 'touchCancel', touchPoints: [] });
    await advance(120);
    await snapshot('touch-cancel');
    await touch.detach();
    await advance(1600);
    await snapshot('touch-recovered');
    const afterCancel = await takeAtBall();
    const [afterCancelX, afterCancelY] = location(afterCancel);
    await drag(afterCancelX, afterCancelY, afterCancelX - 0.04, afterCancelY + 0.02, 80);
    await snapshot('touch-regrab');
    await page.mouse.up();
    await advance(120);
    await snapshot('touch-release');
    results.frameCount = frame;
    results.elapsedMs = elapsedMs;
    results.final = await page.evaluate(() => window.__snow.snapshot());
    fs.writeFileSync(path.join(target, 'evidence.json'), JSON.stringify(results, null, 2));
    console.log(JSON.stringify(results, null, 2));
  } finally {
    await browser.close();
  }
}

main().catch(error => {
  console.error(error.stack || error);
  process.exitCode = 1;
});
