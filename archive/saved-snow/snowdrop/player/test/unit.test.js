import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { createRequire } from 'node:module';
import { fileURLToPath } from 'node:url';

import { MODE, createStateMachine, frameKeyForAngle } from '../src/core/state.js';
import { ACTION_NAMES, parseCommand } from '../src/core/actions.js';
import { commandForHotspot, hitTest } from '../src/core/hotspots.js';
import { angleFromDrag, isTap, resolveKey } from '../src/core/input.js';
import { makeScene } from './fixtures/make-scene.js';
import { createRenderer } from '../src/render/renderer.js';
import { createChime } from '../src/audio/chime.js';

const require = createRequire(import.meta.url);
const HERE = path.dirname(fileURLToPath(import.meta.url));
const build = require('../build.cjs');

function keyEvent(key, extra = {}) {
  return {
    key,
    ctrlKey: false,
    metaKey: false,
    altKey: false,
    target: { tagName: 'DIV', isContentEditable: false },
    ...extra,
  };
}

test('the command contract accepts exactly the documented actions', () => {
  assert.deepEqual([...ACTION_NAMES], [
    'look',
    'greet',
    'play',
    'sleep',
    'wake',
    'chime',
    'quiet',
    'mute',
  ]);
});

test('look accepts whole angles from -12 to 12 and rejects everything else', () => {
  assert.deepEqual(parseCommand('look', -12), { ok: true, action: 'look', value: -12 });
  assert.deepEqual(parseCommand('look', 0), { ok: true, action: 'look', value: 0 });
  assert.deepEqual(parseCommand('look', 12), { ok: true, action: 'look', value: 12 });

  assert.equal(parseCommand('look', 13).ok, false);
  assert.equal(parseCommand('look', -13).ok, false);
  assert.equal(parseCommand('look', 1.5).ok, false);
  assert.equal(parseCommand('look', '3').ok, false);
  assert.equal(parseCommand('look').ok, false);
  assert.equal(parseCommand('look', 13).reason, 'out-of-range');
  assert.equal(parseCommand('look', 1.5).reason, 'not-an-integer');
});

test('unknown actions and wrong value types are rejected', () => {
  assert.equal(parseCommand('dance', undefined).ok, false);
  assert.equal(parseCommand('dance', undefined).reason, 'unknown-action');
  assert.equal(parseCommand(42, undefined).ok, false);
  assert.equal(parseCommand(undefined, undefined).ok, false);
  assert.equal(parseCommand('greet', 1).ok, false);
  assert.equal(parseCommand('quiet', 'yes').ok, false);
  assert.equal(parseCommand('quiet', 1).ok, false);
  assert.equal(parseCommand('mute', null).ok, false);
  assert.equal(parseCommand('quiet', true).ok, true);
  assert.equal(parseCommand('mute', false).ok, true);
  assert.equal(parseCommand('greet').ok, true);
  assert.equal(parseCommand('greet', undefined).ok, true);
});

test('the state machine starts idle, silent and looking forward', () => {
  const machine = createStateMachine();
  const state = machine.getState();
  assert.equal(state.mode, MODE.IDLE);
  assert.equal(state.angle, 0);
  assert.equal(state.quiet, false);
  assert.equal(state.muted, true);
  assert.equal(state.sequence, null);
});

test('a rejected action leaves the state untouched', () => {
  const machine = createStateMachine();
  const before = machine.getState();
  const result = machine.dispatch('look', 99);
  assert.equal(result.accepted, true);
  assert.equal(machine.getState().angle, 12, 'the machine clamps defensively');
  assert.notEqual(machine.getState(), before, 'a new state object is published');
  assert.equal(before.angle, 0, 'the old state object is never mutated');

  const unknown = machine.dispatch('dance', 1);
  assert.equal(unknown.accepted, false);
  assert.equal(unknown.reason, 'unknown-action');
  assert.equal(machine.getState().mode, MODE.IDLE);
});

test('greet and play stage a sequence and settle back to idle', () => {
  const machine = createStateMachine();
  assert.equal(machine.dispatch('greet').accepted, true);
  assert.equal(machine.getState().mode, MODE.GREET);
  assert.equal(machine.getState().sequence, 'greet');

  assert.equal(machine.dispatch('settle').accepted, true);
  assert.equal(machine.getState().mode, MODE.IDLE);
  assert.equal(machine.getState().sequence, null);

  assert.equal(machine.dispatch('play').accepted, true);
  assert.equal(machine.getState().mode, MODE.PLAY);
});

test('sleep remembers the view and touching the pet begins waking', () => {
  const machine = createStateMachine();
  machine.dispatch('sleep');
  assert.equal(machine.getState().mode, MODE.SLEEP);
  assert.equal(machine.dispatch('look', 4).accepted, true);
  assert.equal(machine.getState().angle, 4);
  assert.equal(machine.getState().mode, MODE.SLEEP);
  assert.equal(machine.dispatch('greet').accepted, true);
  assert.equal(machine.getState().mode, MODE.WAKE);
  machine.dispatch('settle');
  assert.equal(machine.getState().mode, MODE.IDLE);
});

test('the wind chime wakes the pet but does not change an awake pet', () => {
  const machine = createStateMachine();
  assert.equal(machine.dispatch('chime').accepted, true);
  assert.equal(machine.getState().mode, MODE.IDLE);
  machine.dispatch('sleep');
  assert.equal(machine.dispatch('chime').accepted, true);
  assert.equal(machine.getState().mode, MODE.WAKE);
});

test('quiet and mute are plain switches', () => {
  const machine = createStateMachine();
  machine.dispatch('quiet', true);
  assert.equal(machine.getState().quiet, true);
  machine.dispatch('quiet', false);
  assert.equal(machine.getState().quiet, false);
  machine.dispatch('mute', false);
  assert.equal(machine.getState().muted, false);
});

test('subscribers see changes but not repeated identical actions', () => {
  const machine = createStateMachine();
  let calls = 0;
  machine.subscribe(() => {
    calls += 1;
  });
  machine.dispatch('look', 3);
  machine.dispatch('look', 3);
  assert.equal(calls, 1);
});

test('angles map onto the rendered frame keys', () => {
  assert.equal(frameKeyForAngle(0), '12');
  assert.equal(frameKeyForAngle(-12), '00');
  assert.equal(frameKeyForAngle(12), '24');
});

test('the touch targets cover the pet, the ball, the nest and the chime', () => {
  assert.equal(hitTest(0.5, 0.5), 'head');
  assert.equal(hitTest(0.5, 0.69), 'ball');
  assert.equal(hitTest(0.17, 0.82), 'bed');
  assert.equal(hitTest(0.785, 0.13), 'chime');
  assert.equal(hitTest(0.92, 0.95), null);
  assert.equal(hitTest(Number.NaN, 0.5), null);
});

test('the ball target follows the live projection', () => {
  assert.equal(hitTest(0.3, 0.3, { ball: [0.3, 0.3] }), 'ball');
  assert.equal(hitTest(0.5, 0.69, { ball: [0.3, 0.3] }), 'body', 'the ball left its usual spot');
  assert.equal(hitTest(0.5, 0.69), 'ball', 'and comes back with the default projection');
});

test('the nest toggles between sleep and wake', () => {
  assert.equal(commandForHotspot('bed', false), 'sleep');
  assert.equal(commandForHotspot('bed', true), 'wake');
  assert.equal(commandForHotspot('head', false), 'greet');
  assert.equal(commandForHotspot('body', false), 'greet');
  assert.equal(commandForHotspot('ball', false), 'play');
  assert.equal(commandForHotspot('chime', false), 'chime');
  assert.equal(commandForHotspot('nothing', false), null);
});

test('a drag across the stage covers every rendered view', () => {
  assert.equal(angleFromDrag(0, 600, 1200), 12);
  assert.equal(angleFromDrag(0, -600, 1200), -12);
  assert.equal(angleFromDrag(0, 300, 1200), 6);
  assert.equal(angleFromDrag(10, 6000, 1200), 12, 'the result stays inside the range');
  assert.equal(angleFromDrag(0, 100, 0), 0, 'a zero width stage changes nothing');
});

test('a drag never becomes a tap', () => {
  assert.equal(isTap({ moved: false, elapsed: 120 }), true);
  assert.equal(isTap({ moved: true, elapsed: 120 }), false);
  assert.equal(isTap({ moved: false, elapsed: 4000 }), false);
  assert.equal(isTap(null), false);
});

test('keyboard shortcuts map onto the same commands', () => {
  assert.equal(resolveKey(keyEvent('ArrowLeft')).run({ angle: 0 })[0], 'look');
  assert.deepEqual(resolveKey(keyEvent('ArrowRight')).run({ angle: 3 }), ['look', 4]);
  assert.deepEqual(
    resolveKey(keyEvent('ArrowRight', { shiftKey: true })).run({ angle: 3 }, keyEvent('ArrowRight', { shiftKey: true })),
    ['look', 7],
    'shift turns four views at a time',
  );
  assert.deepEqual(resolveKey(keyEvent('Home')).run({ angle: 3 }), ['look', 0]);
  assert.deepEqual(resolveKey(keyEvent('g')).run({}), ['greet']);
  assert.deepEqual(resolveKey(keyEvent('p')).run({}), ['play']);
  assert.deepEqual(resolveKey(keyEvent('s')).run({}), ['sleep']);
  assert.deepEqual(resolveKey(keyEvent('w')).run({}), ['wake']);
  assert.deepEqual(resolveKey(keyEvent('c')).run({}), ['chime']);
  assert.deepEqual(resolveKey(keyEvent('m')).run({ muted: true }), ['mute', false]);
  assert.deepEqual(resolveKey(keyEvent('q')).run({ quiet: false }), ['quiet', true]);
  assert.equal(resolveKey(keyEvent('f')).kind, 'local');
  assert.equal(resolveKey(keyEvent('z')), null);
  assert.equal(resolveKey(keyEvent('g', { ctrlKey: true })), null);
  assert.equal(
    resolveKey(keyEvent('g', { target: { tagName: 'INPUT', isContentEditable: false } })),
    null,
  );
});

test('the bundled player holds no network, storage or timer leftovers', () => {
  const bundle = build.bundleSources();
  for (const forbidden of [
    'fetch(',
    'XMLHttpRequest',
    'localStorage',
    'sessionStorage',
    'indexedDB',
    'WebSocket',
    'EventSource',
    'navigator.sendBeacon',
  ]) {
    assert.equal(bundle.includes(forbidden), false, `${forbidden} must not appear in the player`);
  }
  assert.equal(/^\s*(?:import|export)\b/m.test(bundle), false);
  assert.equal(bundle.includes('function boot'), true);
});

test('the build refuses a scene that is not finished', () => {
  const empty = fs.mkdtempSync(path.join(HERE, 'snowdrop-empty-'));
  assert.throws(
    () => build.collectScene(empty),
    (error) => error.message.includes('Missing 27 file(s)'),
  );
  fs.rmSync(empty, { recursive: true, force: true });
});

test('the build turns a complete scene into one offline document', () => {
  const scene = makeScene(path.join(HERE, 'snowdrop-fixture-'));
  const output = path.join(HERE, 'snowdrop-companion.html');
  const report = build.build({
    scene,
    out: output,
    width: 240,
    quality: 70,
    check: false,
  });

  assert.equal(report.frames, 25);
  assert.deepEqual(report.motions, { hello: 12, idle: 4, blink: 2, nap: 3, chime: 6 });
  assert.deepEqual(report.missingMotions, ['roll']);

  const document = fs.readFileSync(output, 'utf8');
  assert.equal(document.includes('__SNOW_ASSETS__'), false);
  assert.equal(document.includes('__SNOW_BUNDLE__'), false);
  assert.equal(document.includes('http://'), false);
  assert.equal(document.includes('https://'), false);
  assert.equal((document.match(/data:image\/webp;base64,/g) || []).length, 25 + 2 + 27);
  assert.equal(document.includes('window.Snowdrop'), true, 'the api is attached at runtime');

  fs.rmSync(scene, { recursive: true, force: true });
  fs.rmSync(output, { force: true });
});


test('sequences hold their destination, finish, and detect skipped cycle boundaries', () => {
  const renderer = createRenderer({
    canvas: { getContext: () => ({}), width: 1, height: 1 },
    assets: {},
  });
  let done = false;
  const start = performance.now();
  renderer.playSequence([
    { keys: ['12', 'wish'], fps: 10, holdMs: 800 },
    { keys: ['12'], fps: 10 },
  ], { onDone: () => { done = true; } });
  renderer.advance(start + 500);
  assert.equal(renderer.currentKey(), 'wish');
  renderer.advance(start + 1100);
  assert.equal(renderer.currentKey(), '12');
  renderer.advance(start + 1250);
  assert.equal(done, true);

  let cycles = 0;
  const cycleStart = performance.now();
  renderer.playSequence([{ keys: ['12', 'idle:0', 'idle:1'], fps: 2 }], {
    loop: 'pingpong',
    onCycle: () => { cycles += 1; },
  });
  renderer.advance(cycleStart + 2600);
  assert.equal(cycles, 1, 'a skipped exact boundary still reports the cycle');
});

test('the chime is silent by default and resumes without recursion', () => {
  let starts = 0;
  class Context {
    constructor() { this.state = 'suspended'; this.currentTime = 0; this.destination = {}; }
    resume() { this.state = 'running'; return Promise.resolve(); }
    close() { return Promise.resolve(); }
    createGain() {
      return { gain: { value: 0, setValueAtTime() {}, exponentialRampToValueAtTime() {} }, connect() {}, disconnect() {} };
    }
    createOscillator() {
      return { frequency: { setValueAtTime() {} }, connect() {}, disconnect() {}, start() { starts += 1; }, stop() {} };
    }
  }
  const sound = createChime({ contextFactory: Context });
  assert.equal(sound.chime(), false);
  sound.setMuted(false);
  assert.equal(sound.resume(), true);
  assert.equal(sound.chime(), true);
  assert.ok(starts >= 3);
  sound.setMuted(true);
  assert.equal(sound.chime(), false);
  sound.destroy();
});
