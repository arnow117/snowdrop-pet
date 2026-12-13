/**
 * The client: one square shot of a squirrel holding a ball.
 *
 * The whole thing runs from a double click: the meshes, the photographs and
 * the Three.js library are all inside the one file, so nothing is fetched
 * and nothing needs a server.
 *
 * The window.__snow.snapshot() call is how the behaviour is measured: it
 * gives the state, where the ball is on the square screen with the origin
 * at the top left, how far the head has tilted and how far the eyes have
 * closed.
 */

import * as THREE from 'three';

import {
  atlasUrl,
  ballStripesUrl,
  neutralUrl,
  roomUrl,
  sceneBin,
  sceneJson,
} from 'snow-assets';

import { createScene } from './scene.js';
import { createCharacter } from './character.js';
import { createInteraction } from './interaction.js';
import { createReclaim } from './reclaim.js';
import { halfHeightAt, projectPoint } from './loader.js';

const canvas = document.querySelector('#stage');
const ROOM_EDGE = '#ece6dd';
const requestedTake = new URLSearchParams(window.location.search).get('take');
const variant = requestedTake === 'grip' || requestedTake === 'weight' ? requestedTake : 'reclaim';

function fail(message) {
  const note = document.createElement('p');
  note.style.cssText = 'color:#5c5147;font:16px/1.6 system-ui;padding:24px';
  note.textContent = message;
  document.body.replaceChildren(note);
}

let renderer;
try {
  renderer = new THREE.WebGLRenderer({
    canvas,
    antialias: true,
    alpha: false,
    powerPreference: 'high-performance',
  });
} catch (error) {
  fail('这台设备的浏览器没有打开 WebGL。');
  throw error;
}

renderer.outputColorSpace = THREE.SRGBColorSpace;
renderer.toneMapping = THREE.NoToneMapping;
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFSoftShadowMap;

let world;
let character;
let interaction;

try {
  world = createScene({
    sceneJson,
    sceneBin,
    atlasUrl,
    roomUrl,
    ballStripesUrl,
    neutralUrl,
  });
  character = createCharacter(world, { variant });
  interaction = createInteraction(world, character, canvas);
} catch (error) {
  fail(`场景没有打开：${error && error.message ? error.message : error}`);
  throw error;
}

document.body.style.background = ROOM_EDGE;

/** Keep the shot square, so the room and the animal are never stretched. */
function resize() {
  const size = Math.max(1, Math.floor(Math.min(window.innerWidth, window.innerHeight)));
  const left = Math.floor((window.innerWidth - size) / 2);
  const top = Math.floor((window.innerHeight - size) / 2);
  canvas.style.position = 'fixed';
  canvas.style.left = `${left}px`;
  canvas.style.top = `${top}px`;
  canvas.style.width = `${size}px`;
  canvas.style.height = `${size}px`;
  canvas.style.margin = '0';
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
  renderer.setSize(size, size, false);
  world.camera.aspect = 1;
  world.camera.updateProjectionMatrix();
  renderer.render(world.scene, world.camera);
}

window.addEventListener('resize', resize);
resize();

const ballEntry = world.objects.get('ball');
if (!ballEntry) {
  fail('场景里没有球。');
  throw new Error('the exported scene has no ball');
}
const ball = ballEntry.mesh;
const cameraInfo = world.cameraInfo;
const reclaim = createReclaim({
  interaction,
  character,
  ball,
  canvas,
  enabled: variant === 'reclaim',
});

let last = performance.now();
let time = 0;

function frame(now) {
  const dt = Math.min(0.05, Math.max(0, (now - last) / 1000));
  last = now;
  time += dt;
  interaction.update(dt);
  reclaim.update(dt);
  character.update(dt, time);
  world.updateShadows(
    ball.position,
    world.manifest.constants.ballRadius,
    character.paws(),
  );
  renderer.render(world.scene, world.camera);
  window.requestAnimationFrame(frame);
}
window.requestAnimationFrame(frame);

window.__snow = {
  /** Everything the behaviour is measured by. */
  snapshot() {
    const point = projectPoint(cameraInfo, ball.position);
    const radius = world.manifest.constants.ballRadius;
    const half = halfHeightAt(cameraInfo, point ? point.depth : 6);
    return {
      state: interaction.mode,
      ball: {
        x: point ? point.u : 0.5,
        y: point ? 1 - point.v : 0.5,
        r: radius / (2 * half),
      },
      tilt: character.tilt,
      blink: character.blink,
      variant,
      emotion: reclaim.state.phase,
      feeling: reclaim.state.feeling,
      reachingSide: reclaim.state.side,
      reachingAmount: reclaim.state.amount,
      reachingPaws: character.reclaimPose(),
      attempts: reclaim.state.attempts,
      fastTake: reclaim.state.fast,
      contact: character.anatomy.contactSnapshot(),
    };
  },
  /** The world place of the ball, for a test that wants the numbers. */
  ballPosition() {
    return ball.position.toArray();
  },
  ready: true,
};
