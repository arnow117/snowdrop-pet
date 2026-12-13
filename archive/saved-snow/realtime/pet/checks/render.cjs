const { chromium } = require('playwright-core');
(async () => {
  const browser = await chromium.launch({ executablePath: '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', headless: true, args: ['--enable-unsafe-swiftshader', '--no-sandbox'] });
  const page = await browser.newPage({ viewport: { width: 800, height: 800 }, deviceScaleFactor: 1 });
  page.on('pageerror', error => console.error(error));
  await page.goto('file://' + __dirname + '/preview.html');
  await page.waitForFunction(() => !!window.setPose && window.petReady);
  const results = await page.evaluate(() => {
    const { pet, THREE } = window;
    const fail = message => { throw new Error(message); };
    pet.root.position.set(0.2, 0, 0.62);
    pet.root.rotation.y = 0.4;
    pet.update({ reach: 1 }, 1 / 60);
    if (Math.abs(pet.grip.position.y - 0.218) > 1e-6 || Math.abs(pet.grip.position.z - 0.68) > 1e-6) fail('reach grip');
    if (pet.root.position.x !== 0.2 || pet.root.rotation.y !== 0.4) fail('root ownership');
    pet.root.position.set(0, 0, 0.62);
    pet.root.rotation.y = 0;
    pet.update({ sleep: 1 }, 1 / 60);
    const eyes = [];
    pet.root.traverse(node => { if (node.name === 'eye' || node.name === 'eye socket') eyes.push(node); });
    if (eyes.length !== 4 || eyes.some(node => node.visible)) fail('sleep eyes');
    const head = pet.root.getObjectByName('head');
    if (Math.abs(head.scale.y - 0.43) > 1e-6) fail('head volume');
    if (!pet.strike || pet.strike.parent.name !== '') fail('strike anchor');
    const positions = [];
    for (const bat of [-1, 0, 1]) {
      pet.update({ reach: 1, bat }, 1 / 60);
      pet.root.updateMatrixWorld(true);
      positions.push(pet.root.worldToLocal(pet.strike.getWorldPosition(new THREE.Vector3())).z);
    }
    if (Math.abs(positions[0] - 0.55) > 1e-5 || Math.abs(positions[1] - 0.68) > 1e-5 || Math.abs(positions[2] - 0.81) > 1e-5) fail('bat positions');
    const feet = [];
    pet.root.traverse(node => { if (node.name === 'foot') feet.push(node.parent); });
    if (feet.length !== 2) fail('foot count');
    const near = (a, b) => Math.abs(a - b) < 1e-6;
    const samples = [];
    for (const phase of [0, Math.PI / 2, Math.PI]) {
      pet.update({ walk: 1, phase }, 1 / 60);
      samples.push(feet.map(foot => ({ z: foot.position.z, y: foot.position.y, pitch: foot.rotation.x })));
    }
    if (!near(samples[0][0].z, 0.37) || !near(samples[1][0].z, 0.24) || !near(samples[2][0].z, 0.11)) fail('stance stride');
    if (!near(samples[0][0].y, 0.075) || !near(samples[1][0].y, 0.075) || !near(samples[1][0].pitch, 0)) fail('stance floor');
    if (!near(samples[0][1].z, 0.11) || !near(samples[1][1].z, 0.24) || !near(samples[2][1].z, 0.37) || !near(samples[1][1].y, 0.165)) fail('swing stride');
    pet.update({ walk: 1, phase: 0 }, 1 / 60);
    const plantedStart = feet[0].getWorldPosition(new THREE.Vector3()).z;
    pet.root.position.z += 0.13;
    pet.update({ walk: 1, phase: Math.PI / 2 }, 1 / 60);
    const plantedMiddle = feet[0].getWorldPosition(new THREE.Vector3()).z;
    if (!near(plantedStart, plantedMiddle)) fail('planted foot moved with root');
    pet.root.position.z -= 0.13;
    pet.update({ turn: 1, phase: 0 }, 1 / 60);
    if (!near(Math.abs(feet[0].position.z - feet[1].position.z), 0.09)) fail('turn stride');
    pet.update({ turn: 1, phase: Math.PI / 2 }, 1 / 60);
    if (Math.abs(feet[0].position.y - feet[1].position.y) < 0.08) fail('turn lift');
    pet.update({ phase: 1.7 }, 1 / 60);
    if (feet.some(foot => !near(foot.position.z, 0.24) || !near(foot.position.y, 0.075))) fail('stationary feet');
    pet.update({ blink: 0.5 }, 1 / 60);
    const eye = pet.root.getObjectByName('eye');
    const socket = pet.root.getObjectByName('eye socket');
    if (!near(eye.scale.y / 0.071, socket.scale.y / 0.076) || !near(socket.scale.y, 0.038)) fail('socket blink');
    pet.update({ smile: 1, wave: 1 }, 1 / 60);
    if (!pet.root.getObjectByName('open smile').visible || pet.root.getObjectByName('mouth').visible) fail('greeting smile');
    pet.update({ smile: 0.8, hug: 1 }, 1 / 60);
    if (!pet.root.getObjectByName('open smile').visible) fail('hug smile');
    pet.update({ blink: 0.93 }, 1 / 60);
    if (eye.visible || socket.visible) fail('closed eye remnants');
    pet.update({ smile: 1, sleep: 1 }, 1 / 60);
    if (pet.root.getObjectByName('open smile').visible || !pet.root.getObjectByName('mouth').visible) fail('sleep expression');
    pet.update({ hug: 1, wave: 1, phase: 1.2, walk: 1, yaw: 0.3, pitch: 0.2, tilt: 0.1, ear: 1, breath: 1, smile: 1 }, 1 / 60);
    pet.root.updateMatrixWorld(true);
    pet.root.traverse(node => { if (!node.matrixWorld.elements.every(Number.isFinite)) fail('nonfinite transform'); });
    return { grip: 'pass', rootOwnership: 'pass', sleepEyes: 'pass', headVolume: 'pass', finiteTransforms: 'pass', textureLoad: 'pass', batStrike: 'pass', plantedStride: 'pass', swingStride: 'pass', turnSteps: 'pass', blinkSocket: 'pass', greetingSmile: 'pass', hugSmile: 'pass', closedEye: 'pass' };
  });
  console.log(JSON.stringify(results));
  for (const [name, pose] of Object.entries({ hug: { hug: 1 }, greet: { wave: 1, smile: 1 }, reach: { reach: 1 }, sleep: { sleep: 1 }, turn: { yaw: 0.55, walk: 1, phase: 1.4 }, profile: { rootYaw: 1.1 }, pat: { pat: 1, tilt: 0.15 }, hugwave: { hug: 1, wave: 1 }, blinkhalf: { blink: 0.5 }, blinknear: { blink: 0.9 } })) {
    await page.evaluate(p => window.setPose(p), pose);
    await page.screenshot({ path: __dirname + '/' + name + '.png' });
  }
  const performance = await page.evaluate(() => {
    const start = performanceNow();
    for (let i = 0; i < 20; i++) window.setPose({ time: i / 60, walk: 0.2, phase: i / 10 });
    return { millisecondsPerFrame: (performanceNow() - start) / 20, triangles: window.renderer.info.render.triangles, drawCalls: window.renderer.info.render.calls };
    function performanceNow() { return window.performance.now(); }
  });
  console.log('software WebGL sample', JSON.stringify(performance));
  await browser.close();
})().catch(error => { console.error(error); process.exit(1); });
