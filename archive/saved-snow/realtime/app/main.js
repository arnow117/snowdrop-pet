import * as THREE from 'three';
import { createPet } from '../pet/index.js';
import { createWorld } from '../world/index.js';
import { setupFloating } from '../floating/index.js';

const testMode = new URLSearchParams(location.search).get('test') === '1';
const quality = new URLSearchParams(location.search).get('quality') === 'low' ? 'low' : 'high';
const canvas = document.querySelector('#canvas');
const room = document.querySelector('#room');
const controls = document.querySelector('#controls');
let host = window;
let frameId = 0;
let renderer;
try {
  renderer = new THREE.WebGLRenderer({ canvas, antialias: quality === 'high', alpha: false, powerPreference: 'high-performance' });
} catch (error) {
  room.innerHTML = '<p class="unavailable">小屋暂时无法打开<br><small>请使用支持 WebGL 2 的浏览器重试</small></p>';
  throw error;
}
let ready = false;
THREE.DefaultLoadingManager.onLoad = () => {
  ready = true;
  update(0);
  render();
  room.classList.add('ready');
};
renderer.outputColorSpace = THREE.SRGBColorSpace;
renderer.toneMapping = THREE.NoToneMapping;
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFSoftShadowMap;
renderer.setPixelRatio(Math.min(devicePixelRatio || 1, quality === 'low' ? 1 : 2));
const scene = new THREE.Scene();
scene.background = new THREE.Color(0xe8e1d5);
const ceiling = new THREE.Mesh(
  new THREE.PlaneGeometry(4.1, 8.5),
  new THREE.MeshStandardMaterial({ color: 0xeae2d5, roughness: 1, side: THREE.DoubleSide }),
);
ceiling.rotation.x = Math.PI / 2;
ceiling.position.set(0, 3.6, 1);
scene.add(ceiling);
const camera = new THREE.PerspectiveCamera(28, 1, 0.1, 35);
const pet = createPet({ quality });
scene.add(pet.root);
const world = createWorld({ scene, quality, renderer });
const ball = world.ball;
const raycaster = new THREE.Raycaster();
const pointer = new THREE.Vector2();
const floorPlane = new THREE.Plane(new THREE.Vector3(0, 1, 0), 0);
const temp = new THREE.Vector3();
const gripPosition = new THREE.Vector3();
const gripRotation = new THREE.Quaternion();
const ballVelocity = new THREE.Vector3();
const ballRadius = 0.218;
const pose = { time: 0, walk: 0, turn: 0, bat: 0, phase: 0, yaw: 0, pitch: 0, tilt: 0, blink: 0, sleep: 0, hug: 1, reach: 0, wave: 0, pat: 0, smile: 0, ear: 0, breath: 0 };
const state = {
  time: 0, behavior: 'observe', age: 0, position: new THREE.Vector3(0, 0, 0.62),
  heading: 0, carried: true, target: null, next: null, intent: null,
  muted: true, quiet: false, reduced: false, chime: 0, chimeVelocity: 0,
  pointerUntil: 0, lookAt: null, interactionUntil: 0,
  random: testMode ? 71423 : Math.floor(Math.random() * 0x100000000),
  completed: 0, slept: false, wanderCount: 0, active: true,
  chaseAttempts: 0, chaseCooldown: 0,
  nextSleepTime: 27, nextBlink: 4, blinkStart: -1,
};
let pointerDown = null;
let previousFrame = 0;
let uiTimer;
let noteTimer;
let audioContext;
let cameraTurn = 0;
let cameraDistance = 6.25;
let cameraFollow = 0;
let attachBlend = 1;
let cameraTargetTurn = 0;
let gesture = null;
function contactShadow(radius, opacity) {
  const surface = document.createElement('canvas');
  surface.width = surface.height = 128;
  const context = surface.getContext('2d');
  const gradient = context.createRadialGradient(64, 64, 2, 64, 64, 64);
  gradient.addColorStop(0, `rgba(74, 62, 47, ${opacity})`);
  gradient.addColorStop(1, 'rgba(74, 62, 47, 0)');
  context.fillStyle = gradient;
  context.fillRect(0, 0, 128, 128);
  const material = new THREE.MeshBasicMaterial({ map: new THREE.CanvasTexture(surface), transparent: true, depthWrite: false });
  const shadow = new THREE.Mesh(new THREE.PlaneGeometry(radius * 2, radius * 2), material);
  shadow.rotation.x = -Math.PI / 2;
  shadow.renderOrder = 2;
  scene.add(shadow);
  return shadow;
}
const petShadow = contactShadow(0.66, 0.26);
const ballShadow = contactShadow(0.3, 0.28);
const approach = (value, target, speed, dt) => value + (target - value) * (1 - Math.exp(-speed * dt));
const clamp = THREE.MathUtils.clamp;
const wrap = a => Math.atan2(Math.sin(a), Math.cos(a));
function random() {
  state.random = (state.random * 1664525 + 1013904223) >>> 0;
  return state.random / 4294967296;
}
function setBehavior(name, next = null) {
  state.behavior = name;
  state.age = 0;
  state.next = next;
  if (name === 'observe') state.observeDuration = state.time < 60 ? 3 : 2.5 + random() * 3.5;
  if (name === 'bat') {
    state.batStarted = null;
    state.batHit = false;
    state.previousStrikeDistance = null;
    state.contact = null;
  }
}
const bounds = { minX: -1.28, maxX: 1.28, minZ: -0.85, maxZ: 0.82 };
function outsideBed(x, z) {
  return ((x + 1.14) / 1.02) ** 2 + ((z + 0.72) / 0.98) ** 2 >= 1;
}
function lineClear(a, b) {
  const distance = Math.hypot(b.x - a.x, b.z - a.z);
  const samples = Math.max(1, Math.ceil(distance / 0.025));
  for (let i = 0; i <= samples; i++) {
    const t = i / samples;
    if (!outsideBed(THREE.MathUtils.lerp(a.x, b.x, t), THREE.MathUtils.lerp(a.z, b.z, t))) return false;
  }
  return true;
}
// A small visibility graph follows the outside of the bed. It is also used to
// choose reachable pickup points, so the pet never walks a straight chord through it.
function routeTo(destination) {
  const start = { x: state.position.x, z: state.position.z };
  if (!outsideBed(start.x, start.z)) return null;
  const nodes = [start, destination];
  for (let i = 0; i < 64; i++) {
    const angle = i * Math.PI * 2 / 64;
    const x = -1.14 + Math.cos(angle) * 1.06;
    const z = -0.72 + Math.sin(angle) * 1.02;
    if (x >= bounds.minX && x <= bounds.maxX && z >= bounds.minZ && z <= bounds.maxZ) nodes.push({ x, z });
  }
  const distances = nodes.map(() => Infinity);
  const previous = nodes.map(() => -1);
  const visited = nodes.map(() => false);
  distances[0] = 0;
  for (let n = 0; n < nodes.length; n++) {
    let current = -1;
    for (let i = 0; i < nodes.length; i++) {
      if (!visited[i] && (current < 0 || distances[i] < distances[current])) current = i;
    }
    if (current < 0 || !Number.isFinite(distances[current]) || current === 1) break;
    visited[current] = true;
    for (let i = 1; i < nodes.length; i++) {
      if (visited[i] || !lineClear(nodes[current], nodes[i])) continue;
      const distance = distances[current] + Math.hypot(nodes[i].x - nodes[current].x, nodes[i].z - nodes[current].z);
      if (distance < distances[i]) {
        distances[i] = distance;
        previous[i] = current;
      }
    }
  }
  if (!Number.isFinite(distances[1])) return null;
  const path = [];
  for (let i = 1; i !== 0; i = previous[i]) path.unshift(new THREE.Vector3(nodes[i].x, 0, nodes[i].z));
  return { path, distance: distances[1] };
}
function nearestOutside(x, z) {
  if (outsideBed(x, z)) return { x, z };
  let best = null;
  for (let i = 0; i < 128; i++) {
    const angle = i * Math.PI * 2 / 128;
    const candidate = { x: -1.14 + Math.cos(angle) * 1.06, z: -0.72 + Math.sin(angle) * 1.02 };
    if (candidate.x < bounds.minX || candidate.x > bounds.maxX || candidate.z < bounds.minZ || candidate.z > bounds.maxZ) continue;
    const distance = Math.hypot(candidate.x - x, candidate.z - z);
    if (!best || distance < best.distance) best = { ...candidate, distance };
  }
  return best;
}
function afterBedExit(action) {
  if (outsideBed(state.position.x, state.position.z)) return false;
  state.pendingExit = action;
  if (state.behavior === 'waking' || (state.exitingBed && state.behavior === 'walk')) {
    state.next = 'dispatchAfterExit';
  } else if (pose.sleep > 0.05 || state.behavior === 'sleep') {
    setBehavior('waking', 'dispatchAfterExit');
  } else {
    state.exitingBed = true;
    go(-0.66, 0.25, 'dispatchAfterExit', 'bed');
  }
  return true;
}
function dispatchAfterExit() {
  state.exitingBed = false;
  const action = state.pendingExit;
  state.pendingExit = null;
  if (!action) { setBehavior('observe'); return; }
  if (action.type === 'go') go(action.x, action.z, action.next, action.intent);
  else if (action.type === 'play') requestPlay();
  else if (action.type === 'greet' || action.type === 'pat') interact(action.type);
  else setBehavior(action.type);
}
function go(x, z, next, intent = 'walk') {
  x = clamp(x, bounds.minX, bounds.maxX);
  z = clamp(z, bounds.minZ, bounds.maxZ);
  if (intent !== 'bed' && afterBedExit({ type: 'go', x, z, next, intent })) return true;
  let path;
  if (intent === 'bed') path = [new THREE.Vector3(x, 0, z)];
  else {
    const destination = nearestOutside(x, z);
    const route = destination && routeTo(destination);
    if (!route) { setBehavior('observe'); return false; }
    path = route.path;
  }
  state.route = path;
  state.target = state.route.shift();
  state.intent = intent;
  setBehavior('walk', next);
  return true;
}
function say(message) {
  const note = room.querySelector('#note');
  note.textContent = message;
  note.classList.add('show');
  clearTimeout(noteTimer);
  noteTimer = setTimeout(() => note.classList.remove('show'), 1800);
}
function wake() {
  if (afterBedExit({ type: 'observe' })) return;
  state.target = null;
  if (pose.sleep > 0.05 || state.behavior === 'sleep') {
    setBehavior('waking');
  } else {
    setBehavior('observe');
  }
}
function requestSleep(manual = true) {
  if (state.behavior === 'sleep' || state.behavior === 'settle') return;
  state.manualSleep = manual;
  state.interactionUntil = state.time + 4;
  if (!outsideBed(state.position.x, state.position.z)) {
    state.exitingBed = false;
    state.pendingExit = null;
    go(-1.14, -0.52, 'sleep', 'bed');
    return;
  }
  if (state.carried) {
    go(0, 0.08, 'faceForBed');
  } else {
    go(-0.66, 0.25, 'bedEnter');
  }
}
function requestPlay() {
  if (afterBedExit({ type: 'play' })) return;
  state.interactionUntil = state.time + 4;
  state.chaseAttempts = 0;
  state.playHeading = state.completed <= 2 ? 0 : (random() - 0.5) * 1.1;
  if (pose.sleep > 0.05) {
    setBehavior('waking', 'play');
  } else if (state.carried) {
    go(0, 0.08, 'faceForPlay');
  } else {
    chaseBall();
  }
}
function chaseBall() {
  if (gesture?.type === 'ball') return;
  if (++state.chaseAttempts > 3) {
    state.chaseAttempts = 0;
    state.chaseCooldown = state.time + 20;
    setBehavior('observe');
    return;
  }
  let best = null;
  for (let i = 0; i < 32; i++) {
    const angle = i * Math.PI * 2 / 32;
    const x = ball.position.x + Math.sin(angle) * 0.66;
    const z = ball.position.z + Math.cos(angle) * 0.66;
    if (x < bounds.minX || x > bounds.maxX || z < bounds.minZ || z > bounds.maxZ || !outsideBed(x, z)) continue;
    const route = routeTo({ x, z });
    if (route && (!best || route.distance < best.distance)) best = { x, z, distance: route.distance };
  }
  if (best) go(best.x, best.z, 'pickup', 'chase');
  else { state.chaseCooldown = state.time + 20; state.chaseAttempts = 0; setBehavior('observe'); }
}
function sound(kind) {
  if (state.muted) return;
  try {
    audioContext ||= new (window.AudioContext || window.webkitAudioContext)();
    if (audioContext.state === 'suspended') audioContext.resume();
    const now = audioContext.currentTime;
    const tones = kind === 'chime' ? [920, 1370, 1840] : [450, 580];
    tones.forEach((frequency, index) => {
      const oscillator = audioContext.createOscillator();
      const gain = audioContext.createGain();
      oscillator.type = 'sine';
      oscillator.frequency.value = frequency;
      gain.gain.setValueAtTime(0.0001, now + index * 0.04);
      gain.gain.exponentialRampToValueAtTime(kind === 'chime' ? 0.035 : 0.018, now + index * 0.04 + 0.015);
      gain.gain.exponentialRampToValueAtTime(0.0001, now + index * 0.04 + 0.9);
      oscillator.connect(gain).connect(audioContext.destination);
      oscillator.start(now + index * 0.04);
      oscillator.stop(now + index * 0.04 + 0.92);
    });
  } catch (_) { /* Audio is optional. */ }
}
function ring() {
  state.chimeVelocity += 2.2;
  state.lookAt = world.chime.getWorldPosition(new THREE.Vector3());
  state.pointerUntil = state.time + 4;
  if (!afterBedExit({ type: 'listen' }) && pose.sleep < 0.3) setBehavior('listen');
  sound('chime');
}
function interact(kind) {
  state.interactionUntil = state.time + 8;
  if (kind === 'greet') state.greetTilt = (random() < 0.5 ? -1 : 1) * (0.1 + random() * 0.12);
  if (afterBedExit({ type: kind })) return;
  if (pose.sleep > 0.15) {
    setBehavior('waking', kind);
    return;
  }
  if (kind === 'greet' && outsideBed(state.position.x, state.position.z) &&
      (Math.abs(state.position.x) > 0.45 || state.position.z < 0.1)) {
    go(0, 0.55, 'greet');
    return;
  }
  setBehavior(kind);
  sound('touch');
}
function updateBehavior(dt) {
  state.age += dt;
  const behavior = state.behavior;
  let walkTarget = 0;
  let hugTarget = state.carried ? 1 : 0;
  let reachTarget = 0;
  let sleepTarget = behavior === 'sleep' ? 1 : 0;
  let waveTarget = 0;
  let patTarget = 0;
  let smileTarget = 0.12;
  let tiltTarget = 0;
  let batTarget = 0;
  if (behavior === 'walk') {
    const delta = state.target.clone().sub(state.position);
    const distance = Math.hypot(delta.x, delta.z);
    if (distance < 0.025) {
      state.position.x = state.target.x;
      state.position.z = state.target.z;
      if (state.route.length) {
        state.target = state.route.shift();
        return;
      }
      const next = state.next;
      if (next === 'bedEnter') go(-1.14, -0.52, 'sleep', 'bed');
      else if (next === 'sleep') setBehavior('settle');
      else if (next === 'dispatchAfterExit') dispatchAfterExit();
      else if (next === 'goAfterWake') {
        const destination = state.wakeDestination;
        state.wakeDestination = null;
        go(destination.x, destination.z, 'greet');
      } else setBehavior(next || 'observe');
    } else {
      const desiredHeading = Math.atan2(delta.x, delta.z);
      const difference = wrap(desiredHeading - state.heading);
      state.heading += clamp(difference, -2.7 * dt, 2.7 * dt);
      const facing = Math.max(0, Math.cos(difference));
      const speed = (state.intent === 'chase' ? 0.56 : state.intent === 'frolic' ? 0.7 : 0.36) * facing;
      const step = Math.min(distance, speed * dt);
      state.position.x += delta.x / distance * step;
      state.position.z += delta.z / distance * step;
      walkTarget = clamp(speed / 0.45, 0, 1);
      pose.phase += step * (2 * Math.PI / 0.52);
    }
  } else if (behavior === 'putdown') {
    hugTarget = 0;
    reachTarget = 1;
    if (state.age > 1.15 && state.carried) {
      pet.grip.getWorldPosition(gripPosition);
      ball.position.copy(gripPosition);
      ball.position.y = Math.max(ballRadius, ball.position.y);
      state.carried = false;
      const releaseSpeed = state.next === 'bat' ? 0.13 : 0;
      ballVelocity.set(Math.sin(state.heading) * releaseSpeed, 0, Math.cos(state.heading) * releaseSpeed);
    }
    if (state.age > 1.8) {
      if (state.next === 'bedApproach') go(-0.66, 0.25, 'bedEnter');
      else setBehavior(state.next || 'observe');
    }
  } else if (behavior === 'faceForPlay' || behavior === 'faceForBed') {
    const targetHeading = behavior === 'faceForPlay' ? state.playHeading : 0;
    const difference = wrap(targetHeading - state.heading);
    state.heading += clamp(difference, -1.7 * dt, 1.7 * dt);
    if (Math.abs(difference) < 0.04) setBehavior('putdown', behavior === 'faceForBed' ? 'bedApproach' : 'bat');
  } else if (behavior === 'bat') {
    reachTarget = 1;
    tiltTarget = 0.15;
    const dx = ball.position.x - state.position.x;
    const dz = ball.position.z - state.position.z;
    const turn = wrap(Math.atan2(dx, dz) - state.heading);
    state.heading += clamp(turn, -1.3 * dt, 1.3 * dt);
    if (pose.reach > 0.95 && Math.abs(turn) < 0.12 && state.batStarted === null) state.batStarted = state.age;
    if (state.batStarted !== null) {
      const elapsed = state.age - state.batStarted;
      if (elapsed < 0.4) batTarget = -elapsed / 0.4;
      else if (elapsed < 1.05) batTarget = -1 + 2 * (elapsed - 0.4) / 0.65;
      else batTarget = Math.max(0, 1 - (elapsed - 1.05) / 0.45);
      if (elapsed > 1.55) setBehavior('watchBall');
    }
    if (state.age > 4) setBehavior('watchBall');
  } else if (behavior === 'watchBall') {
    state.lookAt = ball.position;
    state.pointerUntil = state.time + 0.2;
    if (state.age > 2.2 && !gesture) chaseBall();
  } else if (behavior === 'pickup') {
    const dx = ball.position.x - state.position.x;
    const dz = ball.position.z - state.position.z;
    state.heading += clamp(wrap(Math.atan2(dx, dz) - state.heading), -2.7 * dt, 2.7 * dt);
    reachTarget = 1;
    hugTarget = 0;
    if (state.age > 1.0 && !state.carried) {
      pet.grip.getWorldPosition(gripPosition);
      if (gripPosition.distanceTo(ball.position) < 0.4 && ballVelocity.length() < 0.65) {
        state.carried = true;
        state.chaseAttempts = 0;
        attachBlend = 0;
        ballVelocity.set(0, 0, 0);
      }
    }
    if (state.age > 1.8) {
      if (state.carried) setBehavior('lift');
      else if (state.age > 2.4) chaseBall();
    }
  } else if (behavior === 'lift') {
    hugTarget = 1;
    if (state.age > 1.1) {
      const distanceToPresentation = Math.hypot(state.position.x, state.position.z - 0.4);
      if (distanceToPresentation < 0.2) setBehavior('present');
      else go(0, 0.4, 'present');
    }
  } else if (behavior === 'settle') {
    state.heading += clamp(wrap(-state.heading), -2.2 * dt, 2.2 * dt);
    if (Math.abs(wrap(state.heading)) < 0.04) setBehavior('sleep');
  } else if (behavior === 'sleep') {
    if (state.age <= dt) {
      state.sleepDuration = state.manualSleep || state.slept ? 35 + random() * 50 : 9;
      state.nextSleepTime = state.time + state.sleepDuration + 120 + random() * 180;
      state.slept = true;
    }
    if (state.age > state.sleepDuration && state.time > state.interactionUntil) setBehavior('waking');
  } else if (behavior === 'waking') {
    if (pose.sleep < 0.08 && state.age > 0.7) {
      const next = state.next;
      state.exitingBed = true;
      go(-0.66, 0.25, next === 'play' ? 'resumePlay' : next || 'observe', 'bed');
    }
  } else if (behavior === 'resumePlay') {
    requestPlay();
  } else if (behavior === 'greet') {
    if (state.age > 0.4) state.heading += clamp(wrap(-state.heading), -1.4 * dt, 1.4 * dt);
    waveTarget = state.carried ? 0 : (state.age < 2 ? 1 : 0);
    smileTarget = 0.8;
    tiltTarget = state.carried ? clamp(state.greetTilt || 0, -0.03, 0.03) : state.greetTilt || 0.16;
    if (state.age > 2.2) setBehavior('observe');
  } else if (behavior === 'pat') {
    patTarget = 1;
    smileTarget = 0.9;
    tiltTarget = 0.16 * Math.sin(state.age * 2.4);
    if (state.age > 2 && !gesture) setBehavior('observe');
  } else if (behavior === 'dragLook') {
    if (!gesture) setBehavior('watchBall');
  } else if (behavior === 'listen') {
    tiltTarget = 0.18;
    if (state.age > 3.5) setBehavior('observe');
  } else if (behavior === 'cuddle') {
    smileTarget = 0.5;
    if (state.age > 3.5) setBehavior('observe');
  } else if (behavior === 'present') {
    state.heading += clamp(wrap(-state.heading), -2.2 * dt, 2.2 * dt);
    smileTarget = 0.5;
    if (state.age > 3) setBehavior('observe');
  } else if (behavior === 'observe') {
    tiltTarget = 0.06 * Math.sin(state.time * 0.5);
    if (state.age > (state.observeDuration || 3) && state.time > state.interactionUntil && !gesture) {
      state.completed++;
      if (state.time > state.nextSleepTime) requestSleep(false);
      else if (state.carried && state.completed >= 2 && random() < 0.55) requestPlay();
      else if (!state.carried && state.time > state.chaseCooldown && random() < 0.35) chaseBall();
      else {
        const destinations = [[0.65, 0.28], [-0.35, 0.55], [0.95, -0.25], [0.1, -0.25]];
        const target = destinations[(state.wanderCount++) % destinations.length];
        const variation = state.time < 60 ? 0 : 0.28;
        go(target[0] + (random() - 0.5) * variation, target[1] + (random() - 0.5) * variation, 'observe', random() < 0.35 ? 'frolic' : 'walk');
      }
    }
  }
  pose.walk = approach(pose.walk, walkTarget, 7, dt);
  pose.bat = batTarget;
  pose.hug = approach(pose.hug, hugTarget, 5, dt);
  pose.reach = approach(pose.reach, reachTarget, 5, dt);
  pose.sleep = approach(pose.sleep, sleepTarget, 2.5, dt);
  pose.wave = approach(pose.wave, waveTarget, 5, dt);
  pose.pat = approach(pose.pat, patTarget, 4, dt);
  pose.smile = approach(pose.smile, smileTarget, 3, dt);
  pose.tilt = approach(pose.tilt, tiltTarget, 3, dt);
  let yaw = 0;
  let pitch = 0;
  if (gesture?.type === 'ball') {
    state.lookAt = ball.position.clone();
    state.pointerUntil = state.time + 0.2;
  }
  if (state.lookAt && state.time < state.pointerUntil) {
    const dx = state.lookAt.x - state.position.x;
    const dz = state.lookAt.z - state.position.z;
    const distance = Math.hypot(dx, dz);
    yaw = distance < 0.3 ? 0 : clamp(wrap(Math.atan2(dx, dz) - state.heading), -0.48, 0.48);
    pitch = clamp((state.lookAt.y - 1.1) * 0.28, -0.2, 0.24);
    if (['dragLook', 'pat', 'listen'].includes(behavior) && state.age > 0.55 && distance > 0.4) {
      state.heading += clamp(wrap(Math.atan2(dx, dz) - state.heading), -0.65 * dt, 0.65 * dt);
    }
  } else {
    yaw = 0.09 * Math.sin(state.time * 0.45);
  }
  pose.yaw = approach(pose.yaw, yaw, 3, dt);
  pose.pitch = approach(pose.pitch, pitch, 3, dt);
  if (state.time >= state.nextBlink) {
    state.blinkStart = state.time;
    state.nextBlink = state.time + 3.4 + random() * 4;
  }
  const blinkAge = state.time - state.blinkStart;
  pose.blink = pose.sleep > 0.5 ? 1 : clamp(1 - Math.abs(blinkAge - 0.12) / 0.12, 0, 1);
  pose.ear = state.reduced ? 0 : Math.max(0, Math.sin(state.time * 0.8 - 1.4)) ** 12;
  pose.breath = Math.sin(state.time * 2) * (state.reduced ? 0.3 : 1);
}
function updateBall(dt) {
  if (state.carried) {
    pet.grip.getWorldPosition(gripPosition);
    pet.grip.getWorldQuaternion(gripRotation);
    attachBlend = Math.min(1, attachBlend + dt * 2.4);
    ball.position.lerp(gripPosition, attachBlend);
    ball.quaternion.slerp(gripRotation, Math.min(1, dt * 5));
    return;
  }
  if (gesture?.type === 'ball') return;
  ballVelocity.y -= 5.5 * dt;
  ball.position.addScaledVector(ballVelocity, dt);
  if (ball.position.y < ballRadius) {
    ball.position.y = ballRadius;
    if (ballVelocity.y < -0.2) ballVelocity.y *= -0.45;
    else ballVelocity.y = 0;
    const friction = Math.exp(-1.4 * dt);
    ballVelocity.x *= friction;
    ballVelocity.z *= friction;
  }
  for (const [axis, min, max] of [['x', -1.55, 1.55], ['z', -1.25, 1.11]]) {
    if (ball.position[axis] < min || ball.position[axis] > max) {
      ball.position[axis] = clamp(ball.position[axis], min, max);
      ballVelocity[axis] = 0;
    }
  }
  const bedX = (ball.position.x + 1.14) / 0.96;
  const bedZ = (ball.position.z + 0.72) / 0.9;
  const bedDistance = Math.hypot(bedX, bedZ);
  if (bedDistance < 1 && ball.position.y < 0.55) {
    const nx = bedDistance > 0.001 ? bedX / bedDistance : 0;
    const nz = bedDistance > 0.001 ? bedZ / bedDistance : 1;
    ball.position.x = -1.14 + nx * 0.96;
    ball.position.z = -0.72 + nz * 0.9;
    const normal = new THREE.Vector3(nx, 0, nz).normalize();
    const intoBed = ballVelocity.dot(normal);
    if (intoBed < 0) ballVelocity.addScaledVector(normal, -1.5 * intoBed);
  }
  const horizontal = new THREE.Vector3(ballVelocity.x, 0, ballVelocity.z);
  if (horizontal.lengthSq() > 0.00001) {
    const axis = new THREE.Vector3(horizontal.z, 0, -horizontal.x).normalize();
    ball.quaternion.premultiply(new THREE.Quaternion().setFromAxisAngle(axis, horizontal.length() * dt / ballRadius));
  }
}
function update(dt) {
  state.time += dt;
  pose.time = state.time;
  const previousHeading = state.heading;
  updateBehavior(dt);
  const headingChange = wrap(state.heading - previousHeading);
  const turnVelocity = dt > 0 ? clamp(headingChange / dt / 2.7, -1, 1) : 0;
  pose.turn = approach(pose.turn, turnVelocity, 8, dt);
  pose.phase += Math.abs(headingChange) * 3.2;
  const bedProximity = Math.hypot((state.position.x + 1.14) / 0.65, (state.position.z + 0.72) / 0.62);
  const inBed = (state.intent === 'bed' || pose.sleep > 0.05) && bedProximity < 1;
  const bedHeight = inBed ? 0.24 * clamp((1 - bedProximity) * 3, 0, 1) : 0;
  state.position.y = approach(state.position.y, bedHeight, 5, dt);
  pet.root.position.copy(state.position);
  pet.root.rotation.y = state.heading;
  pet.update(pose, dt);
  pet.root.updateMatrixWorld(true);
  if (state.behavior === 'bat' && !state.batHit && state.batStarted !== null && pose.reach > 0.95 && pet.strike) {
    const strikePosition = pet.strike.getWorldPosition(new THREE.Vector3());
    const distance = strikePosition.distanceTo(ball.position);
    const contactDistance = ballRadius + 0.06;
    if (state.age - state.batStarted >= 0.4 && state.previousStrikeDistance > contactDistance && distance <= contactDistance) {
      state.contact = { before: state.previousStrikeDistance, distance, time: state.time };
      const direction = new THREE.Vector3(Math.sin(state.heading), 0, Math.cos(state.heading));
      ballVelocity.addScaledVector(direction, 0.85);
      ballVelocity.y = 0.24;
      state.batHit = true;
    }
    state.previousStrikeDistance = distance;
  }
  updateBall(dt);
  petShadow.position.set(state.position.x, pose.sleep > 0.4 ? 0.255 : 0.012, state.position.z);
  ballShadow.position.set(ball.position.x, 0.014, ball.position.z);
  ballShadow.material.opacity = clamp(1 - (ball.position.y - ballRadius) * 0.8, 0.15, 1);
  state.chimeVelocity += (-5 * state.chime - 1.4 * state.chimeVelocity) * dt;
  state.chime += state.chimeVelocity * dt;
  world.update({ time: state.time, chime: state.chime }, dt);
  cameraTurn = approach(cameraTurn, cameraTargetTurn, 2, dt);
  const showBall = !state.carried && pose.sleep < 0.4 && state.position.distanceTo(ball.position) < 2.7;
  const left = Math.min(state.position.x - 0.78, showBall ? ball.position.x - 0.25 : Infinity);
  const right = Math.max(state.position.x + 0.78, showBall ? ball.position.x + 0.25 : -Infinity);
  const followTarget = clamp((left + right) * 0.5, -0.55, 0.55);
  const halfWidth = Math.max(followTarget - left, right - followTarget);
  const frontZ = Math.max(state.position.z + 0.45, showBall ? ball.position.z + 0.22 : -Infinity);
  const desiredDistance = clamp(frontZ + halfWidth / Math.tan(THREE.MathUtils.degToRad(14)) * 1.12, 6.25, 8.2);
  cameraDistance = approach(cameraDistance, desiredDistance, 0.65, dt);
  cameraFollow = approach(cameraFollow, followTarget, 0.8, dt);
  camera.position.set(Math.sin(cameraTurn) * 2.3 + cameraFollow, 1.75, cameraDistance);
  camera.lookAt(cameraFollow, 1.05, 0.35);
}
function render() {
  if (typeof world.render === 'function') world.render(camera, pet.root.position);
  else renderer.render(scene, camera);
}
function step(seconds) {
  if (!testMode) return false;
  let remaining = clamp(Number(seconds) || 0, 0, 120);
  while (remaining > 0.000001) {
    const dt = Math.min(1 / 60, remaining);
    update(dt);
    remaining -= dt;
  }
  render();
  return true;
}
function frame(now) {
  if (!testMode && state.active && ready) {
    if (previousFrame) {
      let elapsed = Math.min((now - previousFrame) / 1000, 1);
      while (elapsed > 0.000001) {
        const dt = Math.min(elapsed, 1 / 60);
        update(dt);
        elapsed -= dt;
      }
    }
    render();
  }
  previousFrame = now;
  frameId = host.requestAnimationFrame(frame);
}
function resize() {
  const size = room.clientWidth;
  renderer.setSize(size, size, false);
  camera.aspect = 1;
  camera.updateProjectionMatrix();
  render();
}
function fromEvent(event) {
  const rect = canvas.getBoundingClientRect();
  pointer.set((event.clientX - rect.left) / rect.width * 2 - 1, -(event.clientY - rect.top) / rect.height * 2 + 1);
  raycaster.setFromCamera(pointer, camera);
}
function visibleHit(object) {
  return raycaster.intersectObject(object, true).find(hit => {
    for (let node = hit.object; node; node = node.parent) if (!node.visible) return false;
    const materials = Array.isArray(hit.object.material) ? hit.object.material : [hit.object.material];
    return materials.some(material => material && material.visible && material.colorWrite !== false && material.opacity > 0);
  });
}
function closestInteractive() {
  const objects = [['ball', ball], ['pet', pet.root], ['chime', world.chime], ['bed', world.bed]];
  const hits = objects.map(([name, object]) => ({ name, hit: visibleHit(object) })).filter(item => item.hit);
  hits.sort((a, b) => a.hit.distance - b.hit.distance);
  return hits[0]?.name || 'floor';
}
function floorPoint() { return raycaster.ray.intersectPlane(floorPlane, new THREE.Vector3()); }
function lookAtPointer() {
  const face = state.position.clone().add(new THREE.Vector3(0, 1.35, 0));
  const normal = camera.getWorldDirection(new THREE.Vector3());
  const plane = new THREE.Plane().setFromNormalAndCoplanarPoint(normal, face);
  const hit = raycaster.ray.intersectPlane(plane, new THREE.Vector3());
  if (!hit) return;
  const right = new THREE.Vector3().setFromMatrixColumn(camera.matrixWorld, 0);
  const offset = clamp(hit.clone().sub(face).dot(right), -1.2, 1.2);
  const forward = new THREE.Vector3(Math.sin(state.heading), 0, Math.cos(state.heading));
  state.lookAt = face.addScaledVector(forward, 1.4).addScaledVector(right, offset);
  state.lookAt.y = clamp(hit.y, 0.6, 2.2);
  state.pointerUntil = state.time + 1.5;
}
function activity() {
  room.classList.remove('idle');
  clearTimeout(uiTimer);
  uiTimer = setTimeout(() => { room.classList.add('idle'); controls.classList.remove('open'); }, 5000);
}
function pointerStart(event) {
  if (pointerDown) return;
  event.preventDefault();
  activity();
  fromEvent(event);
  canvas.setPointerCapture(event.pointerId);
  pointerDown = { id: event.pointerId, x: event.clientX, y: event.clientY, time: performance.now(), hit: null };
  const picked = closestInteractive();
  if (picked === 'ball') {
    pointerDown.hit = 'ball';
    const dragPlane = new THREE.Plane(new THREE.Vector3(0, 1, 0), -ball.position.y);
    const hit = raycaster.ray.intersectPlane(dragPlane, new THREE.Vector3());
    gesture = { type: 'ball', plane: dragPlane, offset: hit ? ball.position.clone().sub(hit) : new THREE.Vector3(), last: null, lastTime: performance.now(), velocity: new THREE.Vector3() };
    state.carried = false;
    state.interactionUntil = state.time + 8;
    state.chaseAttempts = 0;
    if (!afterBedExit({ type: 'dragLook' })) setBehavior('dragLook');
  } else if (picked === 'pet') {
    pointerDown.hit = 'pet';
    gesture = { type: 'pet' };
  } else if (picked === 'chime') pointerDown.hit = 'chime';
  else if (picked === 'bed') pointerDown.hit = 'bed';
  else pointerDown.hit = 'floor';
}
function pointerMove(event) {
  if (pointerDown && pointerDown.id !== event.pointerId) return;
  activity();
  fromEvent(event);
  if (gesture?.type === 'ball') {
    const point = raycaster.ray.intersectPlane(gesture.plane, new THREE.Vector3());
    if (!point) return;
    point.add(gesture.offset);
    const next = new THREE.Vector3(clamp(point.x, -1.55, 1.55), Math.max(ballRadius, point.y), clamp(point.z, -1.25, 1.11));
    const now = performance.now();
    if (gesture.last) {
      const dt = Math.max(0.016, (now - gesture.lastTime) / 1000);
      gesture.velocity.copy(next).sub(gesture.last).divideScalar(dt).clampLength(0, 3);
    }
    const delta = next.clone().sub(ball.position);
    if (delta.lengthSq()) ball.quaternion.premultiply(new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(delta.z, 0, -delta.x).normalize(), delta.length() / ballRadius));
    ball.position.copy(next);
    gesture.last = next;
    gesture.lastTime = now;
    render();
  } else if (gesture?.type === 'pet' && pointerDown && Math.hypot(event.clientX - pointerDown.x, event.clientY - pointerDown.y) > 8) {
    lookAtPointer();
    if (state.behavior !== 'pat' && state.behavior !== 'waking' && !(state.behavior === 'walk' && state.intent === 'bed')) interact('pat');
  } else if (pointerDown?.hit === 'floor' && Math.abs(event.clientX - pointerDown.x) > 15) {
    cameraTargetTurn = clamp((event.clientX - pointerDown.x) / room.clientWidth * 0.35, -0.2, 0.2);
  } else {
    lookAtPointer();
  }
}
function pointerEnd(event, cancelled = false) {
  if (!pointerDown || pointerDown.id !== event.pointerId) return;
  fromEvent(event);
  const movement = Math.hypot(event.clientX - pointerDown.x, event.clientY - pointerDown.y);
  if (gesture?.type === 'ball') {
    const fresh = performance.now() - gesture.lastTime < 120;
    if (!cancelled && fresh && gesture.velocity.length() > 0.65) {
      ballVelocity.copy(gesture.velocity);
      ballVelocity.y = Math.min(0.8, ballVelocity.length() * 0.3);
    } else ballVelocity.set(0, 0, 0);
    if (state.behavior === 'waking' || (state.exitingBed && state.behavior === 'walk')) {
      state.pendingExit = { type: cancelled ? 'observe' : 'watchBall' };
      state.next = 'dispatchAfterExit';
    }
    else setBehavior(cancelled ? 'observe' : 'watchBall');
  } else if (!cancelled && movement < 12) {
    if (pointerDown.hit === 'pet') interact('greet');
    else if (pointerDown.hit === 'bed') {
      if (pose.sleep > 0.1 || state.behavior === 'sleep') wake();
      else requestSleep();
    } else if (pointerDown.hit === 'chime') ring();
    else if (pointerDown.hit === 'floor') {
      const point = floorPoint();
      if (point) {
        state.interactionUntil = state.time + 5;
        go(point.x, point.z, 'greet', 'walk');
      }
    }
  }
  gesture = null;
  pointerDown = null;
}
function project(name, coords) {
  let point;
  if (name === 'ground') point = new THREE.Vector3(coords?.x || 0, coords?.y || 0, coords?.z || 0);
  else if (name === 'pet') point = state.position.clone().add(new THREE.Vector3(0, 0.9, 0));
  else if (name === 'head') point = state.position.clone().add(new THREE.Vector3(0, 1.48, 0));
  else if (name === 'ball') point = ball.getWorldPosition(new THREE.Vector3());
  else if (name === 'bed') {
    point = world.bed.getWorldPosition(new THREE.Vector3());
    point.x -= 0.38;
    point.y = 0.32;
    point.z += 0.24;
  }
  else if (name === 'chime') point = world.chime.getWorldPosition(new THREE.Vector3());
  else return null;
  point.project(camera);
  const rect = canvas.getBoundingClientRect();
  return { x: rect.left + (point.x + 1) * rect.width / 2, y: rect.top + (1 - point.y) * rect.height / 2, visible: point.z >= -1 && point.z <= 1 };
}
function getState() {
  return { time: state.time, behavior: state.behavior, position: state.position.toArray(), heading: state.heading,
    ball: { position: ball.position.toArray(), velocity: ballVelocity.toArray(), carried: state.carried },
    sleep: pose.sleep, hug: pose.hug, reach: pose.reach, chime: state.chime,
    turn: pose.turn, phase: pose.phase, bat: pose.bat, batHit: !!state.batHit,
    contact: state.contact || null,
    strikeDistance: pet.strike ? pet.strike.getWorldPosition(new THREE.Vector3()).distanceTo(ball.position) : null,
    muted: state.muted, quiet: state.quiet, reduced: state.reduced, active: state.active };
}
function trace(seconds, interval = 1 / 60) {
  const samples = [];
  let elapsed = 0;
  let sinceSample = 0;
  const duration = clamp(Number(seconds) || 0, 0, 120);
  while (elapsed < duration - 0.000001) {
    const dt = Math.min(1 / 60, duration - elapsed);
    update(dt);
    elapsed += dt;
    sinceSample += dt;
    if (sinceSample >= interval - 0.000001) {
      samples.push(getState());
      sinceSample = 0;
    }
  }
  render();
  return samples;
}
function command(name, value) {
  if (name === 'sleep') requestSleep();
  else if (name === 'wake') wake();
  else if (name === 'play') requestPlay();
  else if (name === 'greet') interact('greet');
  else if (name === 'chime') ring();
  else if (name === 'quiet') { state.quiet = value === undefined ? !state.quiet : !!value; room.classList.toggle('pure', state.quiet); }
  else if (name === 'mute') { state.muted = value === undefined ? !state.muted : !!value; syncButtons(); }
  else return false;
  return true;
}
function syncButtons() {
  room.querySelector('[data-action="sound"]').textContent = `声音 ${state.muted ? '关' : '开'}`;
  room.querySelector('[data-action="motion"]').textContent = `减少动态 ${state.reduced ? '开' : '关'}`;
}
canvas.addEventListener('pointerdown', pointerStart);
canvas.addEventListener('pointermove', pointerMove);
canvas.addEventListener('pointerup', pointerEnd);
canvas.addEventListener('pointercancel', event => pointerEnd(event, true));
canvas.addEventListener('lostpointercapture', event => pointerEnd(event, true));
room.querySelector('#menu').addEventListener('click', () => {
  activity();
  if (state.quiet) { command('quiet', false); return; }
  controls.classList.toggle('open');
});
controls.addEventListener('click', event => {
  const action = event.target.dataset.action;
  if (action === 'sound') { state.muted = !state.muted; syncButtons(); if (!state.muted) sound('chime'); }
  if (action === 'quiet') { command('quiet'); controls.classList.remove('open'); say('轻触右上角或按 Q 可返回'); }
  if (action === 'motion') { state.reduced = !state.reduced; syncButtons(); }
  if (action === 'reset') location.reload();
});
function syncVisibility() {
  state.active = !host.document.hidden;
  previousFrame = 0;
}
document.addEventListener('visibilitychange', syncVisibility);
function onKeyDown(event) {
  if (event.repeat || event.altKey || event.ctrlKey || event.metaKey) return;
  const commands = { KeyG: 'greet', KeyP: 'play', KeyS: 'sleep', KeyW: 'wake', KeyC: 'chime', KeyM: 'mute', KeyQ: 'quiet' };
  if (event.code === 'Escape') {
    command('quiet', false);
    controls.classList.remove('open');
  } else if (commands[event.code]) {
    command(commands[event.code]);
    if (event.code === 'KeyQ') controls.classList.remove('open');
  } else return;
  event.preventDefault();
  activity();
}
document.addEventListener('keydown', onKeyDown);
window.addEventListener('resize', resize);
window.Snowdrop = {
  command,
  getState,
  ...(testMode ? { step, trace, render, project, isReady: () => ready, walkTo: (x, z) => go(x, z, 'observe') } : {}),
};
resize();
frameId = host.requestAnimationFrame(frame);
setupFloating({
  room,
  controls,
  say,
  onKeyDown,
  resize,
  onHostChange(nextHost) {
    host.cancelAnimationFrame(frameId);
    if (host !== window) host.document.removeEventListener('visibilitychange', syncVisibility);
    host = nextHost;
    if (host !== window) host.document.addEventListener('visibilitychange', syncVisibility);
    syncVisibility();
    resize();
    frameId = host.requestAnimationFrame(frame);
  },
});
activity();
