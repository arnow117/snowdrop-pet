const assert = require('node:assert/strict');
const path = require('node:path');
const Module = require('node:module');
const fs = require('node:fs');
const test = require('node:test');

const deps = process.env.SNOWDROP_NODE_MODULES || path.resolve(
  __dirname,
  '../../../node_modules',
);
const THREE = require(path.join(deps, 'three'));
const esbuild = require(path.join(deps, 'esbuild'));

function loadApp(file) {
  const source = path.resolve(__dirname, '../embrace/client/app', file);
  const built = esbuild.buildSync({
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
  script._compile(built.outputFiles[0].text, source);
  return script.exports;
}

const { contactStep, contactPressure } = loadApp('grip-contact.js');
const { createCharacter } = loadApp('character.js');

function createWorld(variant) {
  const manifest = JSON.parse(fs.readFileSync(
    path.resolve(__dirname, '../embrace/web/assets/scene.json'),
    'utf8',
  ));
  const character = new THREE.Group();
  const groups = {};
  for (const name of ['body', 'head', 'armL', 'armR', 'feet', 'ball']) {
    groups[name] = new THREE.Group();
    if (name !== 'ball') character.add(groups[name]);
  }
  const objects = new Map();
  for (const node of manifest.nodes) {
    if (node.name === 'body' || node.name === 'coat') continue;
    const mesh = new THREE.Mesh(new THREE.BufferGeometry(), new THREE.MeshBasicMaterial());
    mesh.position.fromArray(node.position);
    mesh.quaternion.set(node.quaternion[1], node.quaternion[2], node.quaternion[3], node.quaternion[0]);
    mesh.scale.fromArray(node.scale);
    (groups[node.group] || groups.body).add(mesh);
    objects.set(node.name, { mesh });
  }
  character.updateMatrixWorld(true);
  const deform = {};
  for (const name of [
    'uCrouch', 'uBallGrip', 'uTissueContact', 'uCheekContact', 'uTiltAngle',
    'uTiltPitch', 'uBlink', 'uReachLean', 'uHeadYaw', 'uMoodDroop',
  ]) deform[name] = { value: 0 };
  deform.uContactTips = { value: Array.from({ length: 6 }, () => new THREE.Vector3()) };
  const world = { manifest, character, groups, objects, textures: { neutral: null }, deform };
  return { world, pet: createCharacter(world, { variant }) };
}

test('contact is bounded, rate limited, and releases in one step', () => {
  let correction = 0;
  for (let index = 0; index < 60; index++) {
    const next = contactStep(0.03, correction, 1 / 60, true);
    assert.ok(Math.abs(next) <= 0.0180001);
    assert.ok(Math.abs(next - correction) <= 0.0030001);
    correction = next;
  }
  assert.ok(correction < 0);
  assert.equal(contactStep(0.03, correction, 1 / 60, false), 0);
  assert.equal(contactStep(0.2, 0, 1 / 60, true), 0);
  assert.equal(contactPressure(0.03, correction, false), 0);
});

test('six visible pad regions measure contact and release without moving the ball', () => {
  const { world, pet } = createWorld('weight');
  const ball = world.objects.get('ball').mesh;
  const initial = ball.position.clone();
  const centre = new THREE.Vector3().fromArray(world.manifest.constants.ballCentre);
  for (let frame = 0; frame < 30; frame++) {
    pet.setArms({ mode: 'hold', centre, radius: world.manifest.constants.ballRadius, grip: 1 });
    pet.update(1 / 60, frame / 60);
  }
  const held = pet.anatomy.contactSnapshot();
  assert.equal(held.active, true);
  assert.equal(held.left.length + held.right.length, 6);
  for (const pad of [...held.left, ...held.right]) {
    assert.ok(Number.isFinite(pad.gapR));
    assert.ok(Math.abs(pad.correctionR) <= 0.018 / world.manifest.constants.ballRadius + 1e-8);
    assert.ok(pad.pressure >= 0 && pad.pressure <= 1);
  }
  assert.ok(ball.position.equals(initial));
  pet.setArms({ mode: 'rest', centre, grip: 0 });
  pet.update(1 / 60, 1);
  const released = pet.anatomy.contactSnapshot();
  assert.equal(released.active, false);
  assert.ok([...released.left, ...released.right].every(pad => pad.correctionR === 0 && pad.pressure === 0));
  assert.ok(ball.position.equals(initial));
});

test('breathing scale is included and grip comparison has no extra pressure shading', () => {
  const { world, pet } = createWorld('grip');
  world.character.scale.set(1.02, 0.98, 1.01);
  const centre = new THREE.Vector3().fromArray(world.manifest.constants.ballCentre);
  pet.setArms({ mode: 'hold', centre, radius: world.manifest.constants.ballRadius, grip: 1 });
  pet.anatomy.update(0, 'hold', 1 / 60);
  const snapshot = pet.anatomy.contactSnapshot();
  assert.ok([...snapshot.left, ...snapshot.right].every(pad => Number.isFinite(pad.gapR)));
  assert.ok(world.deform.uContactTips.value.every(tip => tip.z === 0));
});

test('tangential pressure keeps the same sampled ball-surface contact as grip', () => {
  const grip = createWorld('grip');
  const weight = createWorld('weight');
  for (let frame = 0; frame < 30; frame++) {
    for (const subject of [grip, weight]) {
      const centre = new THREE.Vector3().fromArray(subject.world.manifest.constants.ballCentre);
      subject.pet.setArms({ mode: 'hold', centre, radius: subject.world.manifest.constants.ballRadius, grip: 1 });
      subject.pet.update(1 / 60, frame / 60);
    }
  }
  function samples(subject) {
    const { world, pet } = subject;
    const ball = world.objects.get('ball').mesh.position;
    const radius = world.manifest.constants.ballRadius;
    return [-1, 1].flatMap(side => {
      const arm = pet.anatomy.arms[side];
      const pos = arm.mesh.geometry.attributes.position;
      return arm.fingerSamples.map(indices => {
        let nearest = Infinity;
        for (const index of indices) {
          const dx = pos.getX(index) * world.character.scale.x - ball.x;
          const dy = pos.getY(index) * world.character.scale.y - ball.y;
          const dz = pos.getZ(index) * world.character.scale.z - ball.z;
          nearest = Math.min(nearest, Math.abs(Math.hypot(dx, dy, dz) - radius));
        }
        return nearest / radius;
      });
    });
  }
  const gripErrors = samples(grip);
  const weightErrors = samples(weight);
  for (let index = 0; index < gripErrors.length; index++) {
    assert.ok(
      Math.abs(weightErrors[index] - gripErrors[index]) < 0.006,
      `finger ${index}: grip ${gripErrors[index]}, weight ${weightErrors[index]}`,
    );
  }
});
