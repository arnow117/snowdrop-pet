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
    idleTimer: 0, intentTimer: 0, fatigue: 0, freeBall: true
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
  const plate = document.createElement('canvas');
  plate.width = plate.height = size;
  const sourceFrame = document.createElement('canvas');
  sourceFrame.width = sourceFrame.height = size;
  const sourceCtx = sourceFrame.getContext('2d', { willReadFrequently: true });
  const work = document.createElement('canvas');
  work.width = work.height = size;
  const workCtx = work.getContext('2d', { willReadFrequently: true });
  const groundPatch = document.createElement('canvas');
  groundPatch.width = groundPatch.height = size;
  const reachPatch = document.createElement('canvas');
  reachPatch.width = reachPatch.height = size;
  function makePatch() {
    const p = plate.getContext('2d');
    p.drawImage(images.ground, 0, 0, size, size);
    const g = groundPatch.getContext('2d');
    g.drawImage(plate, 0, 0);
    g.globalCompositeOperation = 'destination-in';
    g.save();
    g.translate(241, 415);
    g.scale(100, 85);
    const mask = g.createRadialGradient(0, 0, .72, 0, 0, 1);
    mask.addColorStop(0, '#000');
    mask.addColorStop(1, 'transparent');
    g.fillStyle = mask;
    g.fillRect(-241 / 100, -415 / 85, size / 100, size / 85);
    g.restore();
    const reach = reachPatch.getContext('2d');
    reach.drawImage(images.reach, 0, 0, size, size);
    reach.globalCompositeOperation = 'destination-in';
    const horizontal = reach.createLinearGradient(200, 0, 282, 0);
    horizontal.addColorStop(0, 'transparent');
    horizontal.addColorStop(.2, '#000');
    horizontal.addColorStop(.8, '#000');
    horizontal.addColorStop(1, 'transparent');
    reach.fillStyle = horizontal;
    reach.fillRect(0, 0, size, size);
    const vertical = reach.createLinearGradient(0, 380, 0, 400);
    vertical.addColorStop(0, 'transparent');
    vertical.addColorStop(1, '#000');
    reach.fillStyle = vertical;
    reach.fillRect(0, 0, size, size);
    makeBallTexture();
  }
  function sourceImage(set, frame) {
    const n = Math.floor(frame);
    const img = frameImage(set, n);
    const cell = n % 25;
    sourceCtx.clearRect(0, 0, size, size);
    sourceCtx.drawImage(img, (cell % 5) * size, Math.floor(cell / 5) * size,
      size, size, 0, 0, size, size);
  }
  function originalBall(set, frame) {
    if (set === 'attention') {
      const keys = [
        [0, 244/480, 331/480], [25, 244/480, 331/480], [30, 252/480, 334/480],
        [35, 275/480, 341/480], [40, 290/480, 345/480], [60, 290/480, 347/480],
        [70, 290/480, 341/480], [75, 274/480, 325/480], [80, 246/480, 313/480],
        [90, 244/480, 327/480], [130, 244/480, 331/480]
      ];
      let i = 0;
      while (i < keys.length - 2 && frame > keys[i + 1][0]) i++;
      const a = keys[i], b = keys[i + 1];
      const t = clamp((frame - a[0]) / (b[0] - a[0]), 0, 1);
      return { x: a[1] + (b[1] - a[1]) * t, y: a[2] + (b[2] - a[2]) * t };
    }
    if (frame >= 99) {
      const keys = [[99,427], [103,424], [105,415], [107,403], [110,378], [115,346], [120,330]];
      let i = 0;
      while (i < keys.length - 2 && frame > keys[i + 1][0]) i++;
      const a = keys[i], b = keys[i + 1];
      const t = clamp((frame - a[0]) / (b[0] - a[0]), 0, 1);
      return { x: 244 / 480, y: (a[1] + (b[1] - a[1]) * t) / 480 };
    }
    if (frame < 33) {
      const keys = [[0,330], [8,328], [12,322], [15,320], [16,329], [17,350],
        [18,380], [19,406], [20,417], [21,410], [23,394], [25,404],
        [27,421], [28,414], [30,407], [32,420]];
      let i = 0;
      while (i < keys.length - 2 && frame > keys[i + 1][0]) i++;
      const a = keys[i], b = keys[i + 1];
      const t = clamp((frame - a[0]) / (b[0] - a[0]), 0, 1);
      return { x: 244 / 480, y: (a[1] + (b[1] - a[1]) * t) / 480 };
    }
    return { x: .5, y: .88 };
  }
  const pawOverlay = document.createElement('canvas');
  pawOverlay.width = pawOverlay.height = size;
  function restorePaw(x, y) {
    const p = pawOverlay.getContext('2d');
    p.clearRect(0, 0, size, size);
    p.globalCompositeOperation = 'source-over';
    p.drawImage(sourceFrame, 0, 0);
    p.globalCompositeOperation = 'destination-in';
    p.save();
    p.translate(x, y);
    p.scale(27, 45);
    const feather = p.createRadialGradient(0, 0, .63, 0, 0, 1);
    feather.addColorStop(0, '#000');
    feather.addColorStop(1, 'transparent');
    p.fillStyle = feather;
    p.fillRect(-x / 27, -y / 45, size / 27, size / 45);
    p.restore();
    workCtx.drawImage(pawOverlay, 0, 0);
  }
  function drawCleanGround(frame) {
    workCtx.drawImage(sourceFrame, 0, 0);
    workCtx.drawImage(groundPatch, 0, 0);
    if (frame >= 84 && frame <= 99) {
      const intensity = clamp((frame - 84) / 12, 0, 1) * .30;
      workCtx.save();
      workCtx.translate(241, 400);
      workCtx.scale(100, 85);
      const shadow = workCtx.createRadialGradient(0, 0, 0, 0, 0, 1);
      shadow.addColorStop(0, `rgba(45, 37, 37, ${intensity})`);
      shadow.addColorStop(1, 'transparent');
      workCtx.fillStyle = shadow;
      workCtx.fillRect(-1, -1, 2, 2);
      workCtx.restore();
      const t = clamp((frame - 84) / 15, 0, 1);
      const y = 360 + t * 39;
      restorePaw(166, y);
      restorePaw(314, y);
      // Preserve the actual face and nose; the ground ball begins below this line.
      const head = pawOverlay.getContext('2d');
      head.clearRect(0, 0, size, size);
      head.globalCompositeOperation = 'source-over';
      head.drawImage(sourceFrame, 0, 0);
      head.globalCompositeOperation = 'destination-in';
      const fade = head.createLinearGradient(0, 367, 0, 378);
      fade.addColorStop(0, '#000');
      fade.addColorStop(1, 'transparent');
      head.fillStyle = fade;
      head.fillRect(0, 0, size, size);
      workCtx.drawImage(pawOverlay, 0, 0);
    }
  }
  const heldOverlay = document.createElement('canvas');
  heldOverlay.width = heldOverlay.height = size;
  function drawCleanHeld(set, frame) {
    workCtx.drawImage(sourceFrame, 0, 0);
    const center = originalBall(set, frame);
    const cx = center.x * size, cy = center.y * size;
    const overlay = heldOverlay.getContext('2d');
    overlay.clearRect(0, 0, size, size);
    const tilt = set === 'attention' ? clamp(Math.min((frame - 30) / 10, (80 - frame) / 10), 0, 1) : 0;
    overlay.globalAlpha = 1;
    const openPaws = set === 'sheet' && frame >= 15 && frame < 99;
    if (openPaws) overlay.drawImage(images.ground, cx - 244, cy - 350, size, size);
    else overlay.drawImage(images.neutral, cx - 244, cy - 331, size, size);
    if (set === 'sheet' && frame >= 99) {
      overlay.globalAlpha = clamp((cy - 380) / 30, 0, 1);
      overlay.drawImage(images.reach, cx - 244, cy - 427, size, size);
    }
    overlay.globalAlpha = tilt;
    overlay.drawImage(images.tilt, cx - 286, cy - 350, size, size);
    overlay.globalAlpha = 1;
    overlay.globalCompositeOperation = 'destination-in';
    overlay.save();
    overlay.translate(cx, cy);
    overlay.scale(70, 66);
    const mask = overlay.createRadialGradient(0, 0, .78, 0, 0, 1);
    mask.addColorStop(0, '#000');
    mask.addColorStop(1, 'transparent');
    overlay.fillStyle = mask;
    overlay.fillRect(-cx / 70, -cy / 66, size / 70, size / 66);
    overlay.restore();
    overlay.globalCompositeOperation = 'source-over';
    workCtx.drawImage(heldOverlay, 0, 0);
    return center;
  }
  function ballPoint() {
    const b = state.ball;
    return { x: b.x * size, y: (b.z - b.height) * size, r: 40 * (0.8 + b.z * 0.23) + (b.heldBlend || 0) * 3 };
  }
  const heldTexture = document.createElement('canvas');
  heldTexture.width = heldTexture.height = 100;
  function captureHeldTexture(center) {
    const h = heldTexture.getContext('2d');
    h.clearRect(0, 0, 100, 100);
    h.globalCompositeOperation = 'source-over';
    h.drawImage(sourceFrame, center.x * size - 33, center.y * size - 33, 66, 66, 0, 0, 100, 100);
    h.globalCompositeOperation = 'destination-in';
    const edge = h.createRadialGradient(50, 50, 47, 50, 50, 50);
    edge.addColorStop(0, '#000');
    edge.addColorStop(1, 'transparent');
    h.fillStyle = edge;
    h.fillRect(0, 0, 100, 100);
  }
  const ballTexture = document.createElement('canvas');
  ballTexture.width = ballTexture.height = 100;
  function makeBallTexture() {
    const textureCtx = ballTexture.getContext('2d');
    textureCtx.drawImage(images.ball, 458, 858, 184, 192, 0, 0, 100, 100);
    textureCtx.globalCompositeOperation = 'destination-in';
    const edge = textureCtx.createRadialGradient(50, 50, 47, 50, 50, 50);
    edge.addColorStop(0, '#000');
    edge.addColorStop(1, 'transparent');
    textureCtx.fillStyle = edge;
    textureCtx.fillRect(0, 0, 100, 100);
  }
  function drawBall(target = ctx) {
    const b = state.ball;
    const pt = ballPoint();
    target.save();
    target.globalAlpha *= clamp(.48 - b.height * .7, .08, .48);
    target.translate(pt.x + 5, b.z * size + pt.r * .95);
    target.scale(pt.r * 1.2, pt.r * .28);
    const shadow = target.createRadialGradient(0, 0, 0, 0, 0, 1);
    shadow.addColorStop(0, '#303447');
    shadow.addColorStop(1, 'transparent');
    target.fillStyle = shadow;
    target.fillRect(-1, -1, 2, 2);
    target.restore();
    target.save();
    target.translate(pt.x, pt.y);
    target.rotate(b.rotation * .38);
    target.drawImage(ballTexture, -pt.r, -pt.r, pt.r * 2, pt.r * 2);
    if (b.heldBlend > 0) {
      target.globalAlpha *= b.heldBlend;
      target.drawImage(heldTexture, -pt.r, -pt.r, pt.r * 2, pt.r * 2);
    }
    target.restore();
  }
  const composite = document.createElement('canvas');
  composite.width = composite.height = size;
  const compositeCtx = composite.getContext('2d');
  function render() {
    const attention = state.mode === 'holding' || state.mode === 'return-neutral';
    const set = attention ? 'attention' : 'sheet';
    const embedded = !state.freeBall && (attention || state.mode === 'lifting' || state.mode === 'release');
    sourceImage(set, state.frame);
    workCtx.clearRect(0, 0, size, size);
    if (embedded) {
      ctx.drawImage(sourceFrame, 0, 0);
      return;
    }
    if (attention || state.mode === 'lifting' || state.mode === 'unlift' || (state.mode === 'release' && state.frame < 19)) {
      drawCleanHeld(set, state.frame);
    } else {
      drawCleanGround(state.frame);
    }
    compositeCtx.clearRect(0, 0, size, size);
    compositeCtx.drawImage(work, 0, 0);
    drawBall(compositeCtx);
    if (state.mode === 'blend-catch') {
      ctx.drawImage(sourceFrame, 0, 0);
      ctx.save();
      ctx.globalAlpha = 1 - state.blend;
      ctx.drawImage(composite, 0, 0);
      ctx.restore();
    } else {
      ctx.drawImage(composite, 0, 0);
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
    if (!state.pointer && state.freeBall) {
      b.x = clamp(b.x + b.vx * dt, 0.09, 0.91);
      b.z = clamp(b.z + b.vz * dt, 0.72, 0.93);
      b.height = Math.max(0, b.height - dt * .55);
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
      state.frame += dt * (state.frame < 78 ? 24 : 12);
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
          state.mode = 'lifting'; state.frame = 99; state.result = 'caught'; state.freeBall = false;
          log('caught', { frame: state.frame });
        }
      }
    } else if (state.mode === 'miss') {
      state.frame -= dt * 24;
      if (state.frame <= 72) { state.mode = 'idle'; state.frame = 72; state.direction = 1; }
    } else if (state.mode === 'recover') {
      state.frame -= dt * 24;
      if (state.frame <= 78) {
        state.frame = 78; state.mode = 'approach'; state.result = 'pending';
        log('approach');
      }
    } else if (state.mode === 'unlift') {
      state.frame -= dt * 24;
      if (state.frame <= 99) {
        state.frame = 99;
        state.mode = state.retryRequested ? 'recover' : 'miss';
        state.retryRequested = false;
      }
    } else if (state.mode === 'lifting') {
      state.frame += dt * 20;
      if (state.frame >= 120) { state.mode = 'holding'; state.frame = 0; }
    } else if (state.mode === 'holding') {
      state.frame = (state.frame + dt * 18) % 130;
    } else if (state.mode === 'return-neutral') {
      const distance = state.neutralFrame - state.frame;
      const step = Math.min(Math.abs(distance), dt * 28);
      state.frame += Math.sign(distance) * step;
      if (Math.abs(distance) <= step) { state.mode = 'release'; state.frame = 0; }
    } else if (state.mode === 'release') {
      state.frame += dt * 30;
      if (state.frame >= 28) { state.mode = 'idle'; state.frame = 38; state.direction = 1; }

    }
  }
  function coordinates(event) {
    const r = canvas.getBoundingClientRect();
    return { x: (event.clientX - r.left) / r.width, y: (event.clientY - r.top) / r.height };
  }
  function currentBallCenter() {
    if (!state.freeBall && ['holding', 'lifting'].includes(state.mode)) {
      return originalBall(state.mode === 'holding' ? 'attention' : 'sheet', state.frame);
    }
    return { x: state.ball.x, y: state.ball.z - state.ball.height };
  }
  function moveBall(point, pointer, now) {
    const b = state.ball;
    const x = clamp(point.x - pointer.offsetX, .09, .91);
    const y = clamp(point.y - pointer.offsetY, .20, .93);
    const dt = Math.max((now - pointer.lastTime) / 1000, .008);
    pointer.vx = clamp((x - b.x) / dt, -1.2, 1.2);
    const newZ = clamp(y, .72, .93);
    pointer.vz = clamp((newZ - b.z) / dt, -1.2, 1.2);
    b.rotation += (x - b.x) * 7;
    if (b.heldBlend > 0) b.heldBlend = Math.max(0, b.heldBlend - Math.abs(x - b.x) / .16);
    b.x = x; b.z = newZ; b.height = newZ - y;
    pointer.lastTime = now;
  }
  function onDown(event) {
    if (state.pointer) return;
    const point = coordinates(event);
    const center = currentBallCenter();
    const hit = Math.hypot(point.x - center.x, point.y - center.y) < .115;
    if (!hit) {
      if (point.x > .2 && point.x < .8 && point.y > .2 && point.y < .75) invite();
      return;
    }
    event.preventDefault();
    canvas.setPointerCapture(event.pointerId);
    const pointer = { id: event.pointerId, offsetX: point.x - center.x, offsetY: point.y - center.y,
      startX: point.x, startY: point.y, lastTime: performance.now(), moved: false };
    state.pointer = pointer;
    state.intentTimer = 0;
    if (state.mode === 'nudge' || state.mode === 'blend-catch') {
      state.mode = 'miss'; state.result = 'missed';
      log('missed', { reason: 'interrupted' });
    }
    state.ball.vx = state.ball.vz = 0;
    log('drag-start', { mode: state.mode, frame: state.frame });
    hint.classList.add('hidden');
  }
  function onMove(event) {
    const pointer = state.pointer;
    if (!pointer || pointer.id !== event.pointerId) return;
    const point = coordinates(event);
    if (!pointer.moved && Math.hypot(point.x - pointer.startX, point.y - pointer.startY) < .008) return;
    if (!pointer.moved) {
      pointer.moved = true;
      if (!state.freeBall) {
        const center = currentBallCenter();
        captureHeldTexture(center);
        state.ball.heldBlend = 1;
        state.ball.x = center.x; state.ball.z = clamp(center.y, .72, .93);
        state.ball.height = state.ball.z - center.y; state.ball.rotation = 0;
        state.freeBall = true;
        if (state.mode === 'holding') {
          const candidates = [0, 80, 129];
          state.neutralFrame = candidates.reduce((best, frame) =>
            Math.abs(frame - state.frame) < Math.abs(best - state.frame) ? frame : best);
          state.mode = 'return-neutral';
        } else {
          state.mode = 'unlift';
          state.result = 'missed';
          log('missed', { reason: 'lifting-interrupted' });
        }
        log('released-to-pointer');
      }
    }
    moveBall(point, pointer, performance.now());
  }
  function onUp(event) {
    const pointer = state.pointer;
    if (!pointer || pointer.id !== event.pointerId) return;
    const cancelled = event.type === 'pointercancel' || event.type === 'lostpointercapture';
    if (pointer.moved && !cancelled) moveBall(coordinates(event), pointer, performance.now());
    state.pointer = null;
    state.ball.vx = state.ball.vz = 0;
    if (pointer.moved && !cancelled && state.freeBall) {
      if ((state.mode === 'miss' || state.mode === 'unlift') && Math.abs(state.ball.x - .5) < .115 && Math.abs(state.ball.z - .88) < .085) {
        if (state.mode === 'unlift') state.retryRequested = true;
        else state.mode = 'recover';
        state.fatigue = Math.min(1, state.fatigue + .2);
      } else {
        state.intentTimer = .35;
      }
    }
    log(event.type);
  }
  canvas.addEventListener('pointerdown', onDown);
  canvas.addEventListener('pointermove', onMove);
  canvas.addEventListener('pointerup', onUp);
  canvas.addEventListener('pointercancel', onUp);
  canvas.addEventListener('lostpointercapture', onUp);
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
