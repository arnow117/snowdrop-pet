const assert = require('node:assert/strict');
const path = require('node:path');
const Module = require('node:module');
const test = require('node:test');

const deps = process.env.SNOWDROP_NODE_MODULES || path.resolve(
  __dirname,
  '../../../node_modules',
);
const THREE = require(path.join(deps, 'three'));
const esbuild = require(path.join(deps, 'esbuild'));
const source = path.resolve(__dirname, '../embrace/client/app/reclaim.js');
const output = esbuild.buildSync({
  entryPoints: [source],
  bundle: true,
  platform: 'node',
  format: 'cjs',
  external: ['three'],
  write: false,
});
const script = new Module(source);
script.filename = source;
script.paths = [deps, ...module.paths];
script._compile(output.outputFiles[0].text, source);
const { createReclaim } = script.exports;

function harness(enabled = true) {
  const listeners = {};
  const canvas = {
    addEventListener(name, listener) {
      (listeners[name] ||= []).push(listener);
    },
  };
  const interaction = {
    state: { mode: 'hold', pointerId: null, previousMode: 'hold', dragDistance: 0, greeted: 0 },
  };
  const character = {
    state: { holdCentre: new THREE.Vector3(0, -0.59, 0.608), tiltTarget: 0, pitchTarget: 0 },
    response: null,
    setReclaim(value) { this.response = value; },
    setTilt(tilt, pitch) { this.state.tiltTarget = tilt; this.state.pitchTarget = pitch; },
    setGaze(value) { this.gaze = value.clone(); },
  };
  const ball = { position: new THREE.Vector3(0, -0.59, 0.608) };
  const controller = createReclaim({ interaction, character, ball, canvas, enabled });
  const emit = (type, timeStamp = 0) => {
    for (const listener of listeners[type] || []) listener({ pointerId: 1, timeStamp });
  };
  return {
    controller,
    interaction,
    character,
    ball,
    down(previousMode = 'hold', time = 0) {
      interaction.state.previousMode = previousMode;
      interaction.state.pointerId = 1;
      interaction.state.dragDistance = 0;
      interaction.state.mode = 'drag';
      emit('pointerdown', time);
    },
    move(x, z, time) {
      const previous = ball.position.clone();
      ball.position.x = x;
      ball.position.z = z;
      interaction.state.dragDistance += previous.distanceTo(ball.position);
      emit('pointermove', time);
    },
    up(type = 'pointerup', time = 100) {
      interaction.state.pointerId = null;
      interaction.state.mode = 'fall';
      emit(type, time);
    },
    tick(seconds) {
      for (let t = 0; t < seconds - 1e-8; t += 0.02) {
        character.state.tiltTarget = 0;
        character.state.pitchTarget = 0;
        controller.update(0.02);
      }
    },
    pat() {
      interaction.state.pointerId = null;
      interaction.state.greeted = 1.2;
      emit('pointerdown');
    },
    otherPointerDown() {
      emit('pointerdown');
    },
  };
}

test('a tap and a small out-and-back movement do not start a reaction', () => {
  const h = harness();
  h.down();
  h.move(0.035, 0.608, 80);
  h.move(0, 0.608, 160);
  h.up();
  h.tick(0.4);
  assert.equal(h.controller.state.attempts, 0);
  assert.equal(h.controller.state.phase, 'idle');
});

test('a taken ball causes one directional attempt and then recovers', () => {
  const h = harness();
  h.interaction.state.greeted = 0.8;
  h.down('hold');
  h.move(-0.16, 0.608, 400);
  h.tick(0.2);
  assert.equal(h.controller.state.attempts, 1);
  assert.equal(h.controller.state.side, -1);
  assert.ok(h.controller.state.amount > 0);
  assert.equal(h.controller.state.fast, false);
  h.tick(3);
  assert.equal(h.controller.state.phase, 'idle');
  h.move(-0.3, 0.608, 3600);
  h.tick(0.2);
  assert.equal(h.controller.state.attempts, 1);
});

test('fast interruption is recognized, and a pat interrupts the feeling', () => {
  const h = harness();
  h.down('lift');
  h.move(0.24, 0.608, 50);
  h.tick(0.12);
  assert.equal(h.controller.state.fast, true);
  assert.equal(h.controller.state.side, 1);
  h.pat();
  assert.equal(h.controller.state.phase, 'idle');
});

test('a ball taken from the floor does not trigger an emotion', () => {
  for (const mode of ['idle', 'fall']) {
    const h = harness();
    h.down(mode);
    h.move(0.30, 0.608, 60);
    h.tick(0.5);
    assert.equal(h.controller.state.attempts, 0);
  }
});

test('returning the ball or restoring a hold interrupts the reaction', () => {
  const h = harness();
  h.down('reach');
  h.move(0.3, 0.608, 80);
  h.tick(0.12);
  h.move(0.01, 0.608, 160);
  h.tick(0.02);
  assert.equal(h.controller.state.phase, 'idle');
  const other = harness();
  other.down('hold');
  other.move(-0.2, 0.608, 100);
  other.tick(0.1);
  other.interaction.state.mode = 'hold';
  other.tick(0.02);
  assert.equal(other.controller.state.phase, 'idle');
});

test('disabled comparison variant does not trigger a reaction', () => {
  const h = harness(false);
  h.down();
  h.move(0.3, 0.608, 50);
  h.tick(1);
  assert.equal(h.controller.state.attempts, 0);
});

test('speed classification remains consistent across 30, 60 and 120 Hz', () => {
  for (const hz of [30, 60, 120]) {
    for (const [duration, expected] of [[1.2, false], [0.12, true]]) {
      const h = harness();
      h.down();
      const count = Math.ceil(duration * hz);
      for (let index = 1; index <= count; index++) {
        const progress = index / count;
        h.move(0.24 * progress, 0.608, 1000 * duration * progress);
        h.tick(1 / hz);
      }
      assert.equal(h.controller.state.fast, expected, `speed at ${hz} Hz`);
      assert.equal(h.controller.state.attempts, 1);
    }
  }
});

test('small jitter with large cumulative distance is ignored', () => {
  const h = harness();
  h.down();
  for (let index = 1; index <= 16; index++) {
    h.move(index % 2 ? 0.04 : -0.04, 0.608, index * 30);
    h.tick(0.02);
  }
  assert.equal(h.controller.state.attempts, 0);
});

test('a separate pointer does not mistake an old pat for a new one', () => {
  const h = harness();
  h.interaction.state.greeted = 1.2;
  h.down();
  h.tick(0.02);
  h.move(0.25, 0.608, 150);
  h.tick(0.1);
  assert.notEqual(h.controller.state.phase, 'idle');
  h.interaction.state.pointerId = 2;
  h.interaction.state.greeted = 1.1;
  // A non-owning pointer is ignored when the prior pat is still decaying.
  h.otherPointerDown();
  h.tick(0.02);
  assert.notEqual(h.controller.state.phase, 'idle');
});
