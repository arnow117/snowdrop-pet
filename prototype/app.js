(() => {
  'use strict';

  const canvas = document.querySelector('canvas');
  const ctx = canvas.getContext('2d');
  const hint = document.querySelector('.hint');
  const size = 480;
  const images = {};
  const load = (name, uri) => new Promise((resolve, reject) => {
    const image = new Image();
    image.onload = () => { images[name] = image; resolve(); };
    image.onerror = reject;
    image.src = uri;
  });
  const clamp = (n, lo, hi) => Math.max(lo, Math.min(hi, n));
  const assets = window.EMBEDDED_ASSETS;
  const frameImage = (set, frame) => images[`${set}-${Math.floor(frame / 25) + 1}`];
  const trace = [];
  const state = {
    mode: 'idle', frame: 45, direction: 1, time: 0,
    ball: { x: 0.5, z: 0.88, height: 0, vx: 0, vz: 0, rotation: 0 },
    pointer: null, pending: null, interest: 0, attempts: 0, result: 'none',
    idleTimer: 0, intentTimer: 0, fatigue: 0
  };
  function log(event, detail = {}) {
    trace.push({ event, time: performance.now(), ...detail });
    if (trace.length > 200) trace.shift();
  }
  function imageFrame(set, frame) {
    const n = Math.floor(frame);
    const img = frameImage(set, n);
    if (!img) return;
    const cell = n % 25;
    ctx.drawImage(img, (cell % 5) * size, Math.floor(cell / 5) * size,
      size, size, 0, 0, size, size);
  }
  // Composite the patch on an offscreen canvas so its alpha never erases the scene.
  const patch = document.createElement('canvas');
  patch.width = patch.height = size;
  function makePatch() {
    const p = patch.getContext('2d');
    p.drawImage(images.clean, 0, 0, size, size);
    // Frame 0's held ball reaches into the upper edge of the ground-ball mask.
    // Replace that small area with an adjacent clean patch of belly fur.
    const fur = document.createElement('canvas');
    fur.width = fur.height = size;
    const f = fur.getContext('2d');
    f.drawImage(images.clean, 370, 860, 340, 102, 164, 350, 151, 45);
    f.globalCompositeOperation = 'destination-in';
    const fade = f.createLinearGradient(0, 380, 0, 395);
    fade.addColorStop(0, 'rgba(0,0,0,1)');
    fade.addColorStop(1, 'rgba(0,0,0,0)');
    f.fillStyle = fade;
    f.fillRect(0, 0, size, size);
    p.drawImage(fur, 0, 0);
    p.globalCompositeOperation = 'destination-in';
    const gradient = p.createRadialGradient(241, 426, 58, 241, 426, 72);
    gradient.addColorStop(0, 'rgba(0,0,0,1)');
    gradient.addColorStop(1, 'rgba(0,0,0,0)');
    p.fillStyle = gradient;
    p.fillRect(0, 0, size, size);
  }
  function ballPoint() {
    const b = state.ball;
    return { x: b.x * size, y: (b.z - b.height) * size, r: 40 * (0.8 + b.z * 0.23) };
  }
  const sphere = document.createElement('canvas');
  sphere.width = sphere.height = 96;
  const sphereCtx = sphere.getContext('2d');
  const colors = [
    [242, 59, 113], [255, 128, 32], [253, 222, 44],
    [92, 187, 57], [25, 141, 189], [56, 76, 171], [213, 64, 160]
  ];
  function paintSphere(angle) {
    const image = sphereCtx.createImageData(96, 96);
    const c = Math.cos(angle), s = Math.sin(angle);
    for (let y = 0; y < 96; y++) {
      for (let x = 0; x < 96; x++) {
        const nx = (x + 0.5 - 48) / 48;
        const ny = (y + 0.5 - 48) / 48;
        const radius2 = nx * nx + ny * ny;
        if (radius2 > 1) continue;
        const nz = Math.sqrt(1 - radius2);
        const rx = nx * c + nz * s;
        const rz = -nx * s + nz * c;
        const stripeCoordinate = -0.7 * rx - 0.7 * ny + 0.16 * rz;
        const band = clamp(Math.floor((-stripeCoordinate + 0.95) / 1.9 * colors.length), 0, colors.length - 1);
        const light = 0.5 + 0.48 * Math.max(0, -0.42 * nx - 0.52 * ny + 0.74 * nz);
        const highlight = Math.pow(Math.max(0, 1 - Math.hypot(nx + 0.34, ny + 0.40) / 0.36), 3) * 190;
        const index = (y * 96 + x) * 4;
        for (let channel = 0; channel < 3; channel++) image.data[index + channel] = colors[band][channel] * light + highlight;
        image.data[index + 3] = clamp((1 - radius2) * 6000, 0, 255);
      }
    }
    sphereCtx.putImageData(image, 0, 0);
  }
  function drawBall() {
    const b = state.ball;
    const pt = ballPoint();
    ctx.save();
    ctx.globalAlpha *= 0.32 * (1 - b.height * 1.7);
    ctx.translate(pt.x + 7, b.z * size + 35);
    ctx.scale(pt.r * 1.2, pt.r * 0.33);
    const shadow = ctx.createRadialGradient(0, 0, 0, 0, 0, 1);
    shadow.addColorStop(0, '#303447');
    shadow.addColorStop(1, 'transparent');
    ctx.fillStyle = shadow;
    ctx.fillRect(-1, -1, 2, 2);
    ctx.restore();
    paintSphere(b.rotation);
    ctx.drawImage(sphere, pt.x - pt.r, pt.y - pt.r, pt.r * 2, pt.r * 2);
  }
  function render() {
    const attention = state.mode === 'holding' || state.mode === 'return-neutral';
    const embedded = attention || state.mode === 'lifting' || state.mode === 'release';
    imageFrame(attention ? 'attention' : 'sheet', state.frame);
    if (!embedded) {
      let opacity = 1;
      if (state.mode === 'blend-catch') opacity = 1 - state.blend;
      if (state.mode === 'blend-release') opacity = state.blend;
      ctx.save();
      ctx.globalAlpha = opacity;
      ctx.drawImage(patch, 0, 0);
      drawBall();
      ctx.restore();
    }
  }
  function invite() {
    if (state.mode !== 'idle') return;
    state.interest += 1;
    const b = state.ball;
    const inReach = Math.abs(b.x - 0.5) < 0.115 && Math.abs(b.z - 0.88) < 0.085;
    if (!inReach || state.fatigue > 0.55) {
      state.attempts++;
      state.result = 'ignored';
      log('ignored', { reason: inReach ? 'tired' : 'out-of-reach', fatigue: state.fatigue });
      return;
    }
    state.attempts++;
    state.fatigue = Math.min(1, state.fatigue + 0.5);
    state.mode = 'approach';
    state.result = 'pending';
    log('approach');
  }
  // Hand positions traced from the fixed camera performance, in normalized stage coordinates.
  const pawKeys = [
    { frame: 78, left: { x: 0.32, z: 0.64, h: 0.08 }, right: { x: 0.68, z: 0.64, h: 0.08 } },
    { frame: 85, left: { x: 0.34, z: 0.74, h: 0.06 }, right: { x: 0.66, z: 0.74, h: 0.06 } },
    { frame: 92, left: { x: 0.36, z: 0.84, h: 0.02 }, right: { x: 0.64, z: 0.84, h: 0.02 } },
    { frame: 97, left: { x: 0.38, z: 0.87, h: 0.01 }, right: { x: 0.62, z: 0.87, h: 0.01 } }
  ];
  function pawAnchors(frame) {
    const index = frame < 85 ? 0 : frame < 92 ? 1 : 2;
    const from = pawKeys[index];
    const to = pawKeys[index + 1];
    const t = clamp((frame - from.frame) / (to.frame - from.frame), 0, 1);
    return ['left', 'right'].map(side => ({
      x: from[side].x + (to[side].x - from[side].x) * t,
      z: from[side].z + (to[side].z - from[side].z) * t,
      height: from[side].h + (to[side].h - from[side].h) * t
    }));
  }
  function advance(dt) {
    const b = state.ball;
    state.fatigue = Math.max(0, state.fatigue - dt * 0.035);
    if (!state.pointer && ['idle', 'approach', 'miss'].includes(state.mode)) {
      b.x = clamp(b.x + b.vx * dt, 0.09, 0.91);
      b.z = clamp(b.z + b.vz * dt, 0.72, 0.93);
      b.rotation += b.vx * dt * 9;
      b.vx *= Math.exp(-3.6 * dt);
      b.vz *= Math.exp(-3.6 * dt);
      if (state.intentTimer > 0 && state.mode === 'idle') {
        state.intentTimer -= dt;
        if (state.intentTimer <= 0) invite();
      }
    }
    if (state.mode === 'idle') {
      state.frame += dt * 9 * state.direction;
      if (state.frame >= 78) { state.frame = 78; state.direction = -1; }
      if (state.frame <= 38) { state.frame = 38; state.direction = 1; }
    } else if (state.mode === 'approach') {
      state.frame += dt * 12;
      if (state.frame >= 96) {
        const paws = pawAnchors(state.frame);
        const closeToBothPaws = paws.every(paw => Math.hypot(b.x - paw.x, b.z - paw.z, b.height - paw.height) < 0.18);
        const inGrip = Math.hypot(b.x - 0.5, b.z - 0.88) < 0.075;
        const contact = !state.pointer && closeToBothPaws && inGrip;
        if (contact) {
          state.mode = 'nudge';
          state.frame = 96;
          state.gripStart = { x: b.x, z: b.z, rotation: b.rotation };
          b.vx = 0; b.vz = 0;
          log('contact', { frame: state.frame });
        } else {
          state.mode = 'miss';
          state.result = 'missed';
          log('missed');
        }
      }
    } else if (state.mode === 'nudge') {
      if (state.pointer) {
        state.mode = 'miss'; state.result = 'missed';
        log('missed');
      } else {
        state.frame += dt * 4;
        const progress = clamp(state.frame - 96, 0, 1);
        b.x = state.gripStart.x + (0.5 - state.gripStart.x) * progress;
        b.z = state.gripStart.z + (0.88 - state.gripStart.z) * progress;
        const turns = Math.round(state.gripStart.rotation / (Math.PI * 2));
        b.rotation = state.gripStart.rotation + (turns * Math.PI * 2 - state.gripStart.rotation) * progress;
        if (progress >= 1) {
          state.mode = 'blend-catch'; state.frame = 97; state.blend = 0;
        }
      }
    } else if (state.mode === 'blend-catch') {
      if (state.pointer) {
        state.mode = 'miss'; state.result = 'missed';
        log('missed');
      } else {
        state.blend = clamp(state.blend + dt / 0.25, 0, 1);
        state.frame = 97 + state.blend * 2;
        if (state.blend >= 1) {
          state.mode = 'lifting'; state.frame = 99; state.result = 'caught';
          log('caught', { frame: state.frame });
        }
      }
    } else if (state.mode === 'miss') {
      state.frame -= dt * 10;
      if (state.frame <= 45) { state.mode = 'idle'; state.direction = 1; }
    } else if (state.mode === 'lifting') {
      state.frame += dt * 20;
      if (state.frame >= 120) { state.mode = 'holding'; state.frame = 0; }
    } else if (state.mode === 'holding') {
      state.frame = (state.frame + dt * 18) % 130;
    } else if (state.mode === 'return-neutral') {
      const distance = state.neutralFrame - state.frame;
      const step = Math.min(Math.abs(distance), dt * 24);
      state.frame += Math.sign(distance) * step;
      if (Math.abs(distance) <= step) {
        state.mode = 'release'; state.frame = 0;
        log('neutral');
      }
    } else if (state.mode === 'release') {
      state.frame += dt * 24;
      if (state.frame >= 28) {
        state.mode = 'blend-release'; state.frame = 28; state.blend = 0;
        b.x = 0.5; b.z = 0.88; b.height = 0; b.rotation = 0;
        log('grounded');
      }
    } else if (state.mode === 'blend-release') {
      state.blend = clamp(state.blend + dt / 0.2, 0, 1);
      state.frame = 28 + state.blend * 4;
      if (state.blend >= 1) {
        state.mode = 'handoff'; state.frame = 32; state.handoff = 0;
        state.handoffStart = { x: b.x, z: b.z };
        log('handoff-start');
      }
    } else if (state.mode === 'handoff') {
      state.frame = Math.min(38, state.frame + dt * 12);
      if (!state.pending) {
        state.mode = 'idle'; state.direction = 1;
        log('released');
      } else {
        state.handoff = clamp(state.handoff + dt / 0.45, 0, 1);
        const t = state.handoff * state.handoff * (3 - 2 * state.handoff);
        const previousX = b.x;
        b.x = state.handoffStart.x + (state.pending.x - state.handoffStart.x) * t;
        b.z = state.handoffStart.z + (state.pending.z - state.handoffStart.z) * t;
        b.rotation += (b.x - previousX) * 9;
        if (state.handoff >= 1) {
          if (state.pending.released) state.intentTimer = 0.85;
          else state.pointer = state.pending;
          state.pending = null;
          state.mode = 'idle'; state.direction = 1;
          log('released');
        }
      }
    }
  }
  function coordinates(event) {
    const r = canvas.getBoundingClientRect();
    return { x: clamp((event.clientX - r.left) / r.width, 0.09, 0.91),
      z: clamp((event.clientY - r.top) / r.height, 0.72, 0.93) };
  }
  function onDown(event) {
    const canRetake = state.mode === 'handoff' && state.pending && state.pending.released;
    if (state.pointer || (state.pending && !canRetake) || ['return-neutral', 'release', 'blend-release'].includes(state.mode)) return;
    const rect = canvas.getBoundingClientRect();
    const px = (event.clientX - rect.left) / rect.width;
    const py = (event.clientY - rect.top) / rect.height;
    const pt = ballPoint();
    const embedded = state.mode === 'holding' || state.mode === 'lifting';
    const hit = embedded ? Math.hypot(px - 0.5, py - 0.69) < 0.14 :
      Math.hypot(px - pt.x / size, py - pt.y / size) < 0.115;
    if (!hit) {
      if (px > 0.2 && px < 0.8 && py > 0.2 && py < 0.75) invite();
      return;
    }
    event.preventDefault();
    if (canRetake) state.pending = null;
    canvas.setPointerCapture(event.pointerId);
    const pos = coordinates(event);
    const pointer = { id: event.pointerId, ...pos, lastX: pos.x, lastZ: pos.z, lastTime: performance.now() };
    state.intentTimer = 0;
    if (embedded) {
      state.pending = pointer;
      if (state.mode === 'holding') {
        const candidates = [0, 80, 129];
        state.neutralFrame = candidates.reduce((best, frame) =>
          Math.abs(frame - state.frame) < Math.abs(best - state.frame) ? frame : best);
        state.mode = 'return-neutral';
      } else {
        // Finish lifting before switching to the release performance.
        state.mode = 'release'; state.frame = 0;
      }
      log('request-release');
    } else {
      if (state.mode === 'handoff') state.mode = 'idle';
      state.pointer = pointer;
      state.ball.vx = state.ball.vz = 0;
      log('drag-start', { mode: state.mode, frame: state.frame });
    }
    hint.classList.add('hidden');
  }
  function onMove(event) {
    const pointer = state.pointer || state.pending;
    if (!pointer || pointer.id !== event.pointerId) return;
    const pos = coordinates(event);
    const now = performance.now();
    const dt = Math.max((now - pointer.lastTime) / 1000, 0.008);
    pointer.vx = clamp((pos.x - pointer.lastX) / dt, -1.2, 1.2);
    pointer.vz = clamp((pos.z - pointer.lastZ) / dt, -1.2, 1.2);
    Object.assign(pointer, pos, { lastX: pos.x, lastZ: pos.z, lastTime: now });
    if (state.pointer) {
      state.ball.rotation += (pos.x - state.ball.x) * 9;
      state.ball.x = pos.x; state.ball.z = pos.z;
    }
  }
  function onUp(event) {
    const pointer = state.pointer || state.pending;
    if (!pointer || pointer.id !== event.pointerId) return;
    if (state.pending) {
      // A release gesture may finish before the animal has opened its paws.
      if (event.type === 'pointercancel') {
        state.pending = null;
      } else {
        state.pending.released = true;
      }
    } else {
      state.pointer = null;
      const stale = performance.now() - pointer.lastTime > 100;
      state.ball.vx = event.type === 'pointercancel' || stale ? 0 : (pointer.vx || 0) * 0.25;
      state.ball.vz = event.type === 'pointercancel' || stale ? 0 : (pointer.vz || 0) * 0.25;
      if (event.type !== 'pointercancel' && (state.mode === 'idle' || state.mode === 'miss')) state.intentTimer = 0.85;
    }
    log(event.type);
  }
  canvas.addEventListener('pointerdown', onDown);
  canvas.addEventListener('pointermove', onMove);
  canvas.addEventListener('pointerup', onUp);
  canvas.addEventListener('pointercancel', onUp);
  window.addEventListener('keydown', event => { if (event.key.toLowerCase() === 'r') location.reload(); });
  window.snowdrop = { state, trace, invite };
  Promise.all(Object.entries(assets).map(([key, value]) => load(key, value))).then(() => {
    makePatch();
    let last = performance.now();
    function tick(now) {
      const dt = Math.min((now - last) / 1000, 0.05);
      last = now;
      advance(dt);
      render();
      requestAnimationFrame(tick);
    }
    requestAnimationFrame(tick);
    setTimeout(() => hint.classList.add('hidden'), 6000);
  }).catch(() => { hint.textContent = '画面加载失败，请重新打开文件'; });
})();
