/**
 * The real hands and feet.
 *
 * The old arms and paws were pink capsules and the old feet were rows of
 * beads.  They are hidden now and only kept because the solver still uses
 * them to decide where a paw should be.
 *
 * What is drawn instead is taken straight from the picture.  The neutral
 * plate shows the arms and the paws with the fingers spread and the gaps
 * between them, so the outline of each one is enough: the rows of the
 * outline are lofted into a volume, and every point of that volume is
 * given the texture position of the pixel it stands for.  The fur is the
 * real fur, the fingers are the real pink, and the light on them is the
 * light in the photograph.
 *
 * The plate is 1254 square with its origin at the top left, the camera is
 * at (0, -6, 1.038) with a focal length of 2960.83 pixels, so a point in
 * the world at depth y sits at
 *
 *   u = 627 + x * f / (6 + y)
 *   v = 627 - (z - 1.038) * f / (6 + y)
 *
 * and the texture reads uv = (u / 1254, 1 - v / 1254).
 */

import * as THREE from 'three';
import { contactPressure, contactStep } from './grip-contact.js';

const PLATE_SIZE = 1254;
const PLATE_CENTRE = 627;
const FOCAL = 2960.83;
const CAMERA_Z = 1.038;

/** The arms and the paws in the neutral plate, as [row, left end, right end]. */
const LEFT_ARM_OUTLINE = [
  [726, 391, 395], [745, 374, 424], [764, 359, 482], [784, 349, 513],
  [803, 345, 528], [811, 344, 541], [822, 342, 546], [830, 341, 552],
  [840, 341, 557], [849, 341, 555], [855, 342, 544], [863, 344, 554],
  [875, 348, 558], [883, 352, 553], [889, 355, 539], [898, 360, 547],
  [908, 368, 543], [916, 378, 528], [928, 396, 506], [939, 427, 481],
  [943, 449, 456],
];

const RIGHT_ARM_OUTLINE = [
  [717, 910, 914], [737, 870, 933], [759, 815, 948], [781, 773, 957],
  [799, 750, 961], [813, 733, 962], [823, 732, 962], [833, 725, 962],
  [843, 721, 962], [851, 724, 961], [855, 737, 961], [866, 725, 959],
  [875, 721, 957], [884, 726, 953], [890, 741, 950], [900, 731, 943],
  [911, 739, 934], [924, 766, 915], [937, 799, 882], [942, 831, 851],
];

/** The feet in the same plate, in the same form. */
const LEFT_FOOT_OUTLINE = [
  [1090, 450, 461], [1105, 413, 497], [1118, 400, 511], [1137, 394, 514],
  [1154, 401, 495], [1161, 421, 478], [1165, 433, 440],
];

const RIGHT_FOOT_OUTLINE = [
  [1090, 830, 843], [1105, 807, 874], [1120, 788, 893], [1136, 784, 899],
  [1154, 796, 892], [1162, 814, 877], [1166, 857, 861],
];

/** Where the solver starts each paw, which is where the arms begin. */
const PAW_START = {
  '-1': new THREE.Vector3(-0.2165, -0.635, 0.5381),
  1: new THREE.Vector3(0.2395, -0.635, 0.5381),
};

/**
 * How much wider the body should be at each height.
 *
 * These are the factors measured on the picture: the lower belly opens out
 * and sits down, the shoulders draw in, and above the head nothing moves.
 */
const BODY_FACTOR = [
  [0, 0.97], [0.08, 1.04], [0.15, 1.08], [0.26, 1.13], [0.38, 1.15],
  [0.48, 1.13], [0.62, 1.055], [0.72, 1.0], [0.83, 0.98], [0.93, 1.02],
  [1.06, 1.046], [1.2, 1.0], [1.5, 1.0],
];

// Extra width follows the lower cheek rather than enlarging the face.
const CHEEK_FACTOR = [
  [0.82, 0], [0.87, 0.055], [0.92, 0.082], [0.97, 0.075],
  [1.02, 0.050], [1.07, 0.031], [1.12, 0.049], [1.16, 0.061],
  [1.20, 0.083], [1.25, 0.096], [1.30, 0.092], [1.37, 0.036],
  [1.47, 0],
];

const RING = 64;
const LAYERS = 6;

/** A smooth factor for a height, from the measured curve. */
function factorAt(z, curve = BODY_FACTOR) {
  if (z <= curve[0][0]) return curve[0][1];
  if (z >= curve[curve.length - 1][0]) return curve[curve.length - 1][1];
  let index = 0;
  while (index < curve.length - 2 && z > curve[index + 1][0]) index += 1;
  const p0 = curve[Math.max(0, index - 1)];
  const p1 = curve[index];
  const p2 = curve[index + 1];
  const p3 = curve[Math.min(curve.length - 1, index + 2)];
  const t = (z - p1[0]) / (p2[0] - p1[0]);
  const t2 = t * t;
  const t3 = t2 * t;
  // A Catmull-Rom through the four neighbouring factors.
  const value =
    0.5 *
    (2 * p1[1] +
      (-p0[1] + p2[1]) * t +
      (2 * p0[1] - 5 * p1[1] + 4 * p2[1] - p3[1]) * t2 +
      (-p0[1] + 3 * p1[1] - 3 * p2[1] + p3[1]) * t3);
  return value;
}

/**
 * Reshape the body and the coat of hair over it.
 *
 * The same factor is used for both, so the hair stays on the animal, and
 * above the head only the sides of the face move.
 */
function reshapeBody(bodyGeometry, coatGeometry) {
  const apply = (geometry) => {
    if (!geometry) return;
    const position = geometry.getAttribute('position');
    for (let index = 0; index < position.count; index += 1) {
      const z = position.getZ(index);
      const x = position.getX(index);
      let factor = factorAt(z);
      if (z > 0.82) {
        // Only the sides of the face move; the middle of it stays put.
        const side = THREE.MathUtils.smoothstep(Math.abs(x), 0.26, 0.49);
        if (z > 0.87) factor = 1 + (factor - 1) * side;
        factor += factorAt(z, CHEEK_FACTOR) * side;
        // Two soft cheek pads project towards the camera while the centre
        // of the nose, mouth, and eyes stays where it was.
        const cheekX = (Math.abs(x) - 0.37) / 0.16;
        const cheekZ = (z - 1.07) / 0.18;
        const front = 1 - THREE.MathUtils.smoothstep(position.getY(index), -0.20, 0.04);
        position.setY(index, position.getY(index) - 0.032 * Math.exp(-cheekX * cheekX - cheekZ * cheekZ) * side * front);
      }
      position.setX(index, x * factor);
    }
    position.needsUpdate = true;
    geometry.computeVertexNormals();
    geometry.computeBoundingSphere();
  };
  apply(bodyGeometry);
  apply(coatGeometry);
}

/** The depth of a point on an arm, and how far along the arm it is. */
function armProfile(side, u, v, left, right, theta) {
  const w = THREE.MathUtils.smootherstep(side < 0 ? u : 1278 - u, 345, 514);
  const wd = THREE.MathUtils.smootherstep(v, 725, 840);
  const depth =
    -0.23 -
    0.16 * wd -
    0.39 * w +
    0.125 * Math.sin(theta) * Math.min(1, (right - left) / 125);
  return { depth, w, wd };
}

/** The depth of a point on a foot. */
function footProfile(side, u, v, left, right, theta) {
  return { depth: -0.295 + 0.085 * Math.sin(theta), w: 0, wd: 0 };
}

/** Interpolate an outline without overshooting its neighbouring samples. */
function outlineAt(outline, index, column, t) {
  const a = outline[index];
  const b = outline[index + 1];
  const span = b[0] - a[0];
  const slope = (b[column] - a[column]) / span;
  const tangent = (previous, next) => {
    if (previous * next <= 0) return 0;
    return (2 * previous * next) / (previous + next);
  };
  let startSlope = slope;
  let endSlope = slope;
  if (index > 0) {
    const previous = outline[index - 1];
    startSlope = tangent((a[column] - previous[column]) / (a[0] - previous[0]), slope);
  }
  if (index + 2 < outline.length) {
    const next = outline[index + 2];
    endSlope = tangent(slope, (next[column] - b[column]) / (next[0] - b[0]));
  }
  const t2 = t * t;
  const t3 = t2 * t;
  const value =
    (2 * t3 - 3 * t2 + 1) * a[column] +
    (t3 - 2 * t2 + t) * span * startSlope +
    (-2 * t3 + 3 * t2) * b[column] +
    (t3 - t2) * span * endSlope;
  return THREE.MathUtils.clamp(value, Math.min(a[column], b[column]), Math.max(a[column], b[column]));
}

/**
 * Loft an outline into a volume.
 *
 * Every row of the outline becomes a ring of points; between two rows a few
 * layers are put in, so the shape is smooth.  Each point keeps the texture
 * position of the pixel it stands for, so the picture lands on it exactly.
 */
function loft(outline, side, profile, onFloor) {
  const rows = [];
  for (let index = 0; index < outline.length - 1; index += 1) {
    const a = outline[index];
    const b = outline[index + 1];
    for (let step = 0; step < LAYERS; step += 1) {
      const t = step / LAYERS;
      rows.push([
        a[0] + (b[0] - a[0]) * t,
        outlineAt(outline, index, 1, t),
        outlineAt(outline, index, 2, t),
      ]);
    }
  }
  rows.push(outline[outline.length - 1].slice());

  const positions = [];
  const uvs = [];
  const indices = [];
  const colours = [];
  const weights = [];
  const fingerWeights = [];
  const depths = [];

  for (const row of rows) {
    const v = row[0];
    const left = row[1];
    const right = row[2];
    const centre = (left + right) / 2;
    const half = (right - left) / 2;
    for (let step = 0; step < RING; step += 1) {
      const theta = (Math.PI * 2 * step) / RING;
      const u = centre + half * Math.cos(theta);
      const shape = profile(side, u, v, left, right, theta);
      let x = ((u - PLATE_CENTRE) * (6 + shape.depth)) / FOCAL;
      let z = CAMERA_Z - ((v - PLATE_CENTRE) * (6 + shape.depth)) / FOCAL;
      if (side < 0) {
        // The left paw reaches a little further round the ball.
        x -= 0.021 * shape.w;
      } else if (!onFloor) {
        // Tuck the right shoulder beneath the cheek without moving the UVs.
        x -= (1 - shape.w) * (0.10 - 0.05 * shape.wd);
      }
      if (onFloor && z < 0) z = 0;
      positions.push(x, shape.depth, z);
      const armRoot = 1 - THREE.MathUtils.smoothstep(v, 727, 815);
      const textureOffset = onFloor ? 0 : 25 * armRoot * (0.7 + 0.3 * shape.w);
      uvs.push(u / PLATE_SIZE, 1 - (v + textureOffset) / PLATE_SIZE);
      // Fade only the upper shoulder and its short chest-facing edge.
      // The wrist and every finger retain full coverage.
      const topCoverage = THREE.MathUtils.smoothstep(v, outline[0][0], outline[0][0] + 32);
      const insideDistance = side < 0 ? right - u : u - left;
      const insideCoverage = THREE.MathUtils.smoothstep(insideDistance, 0, 16);
      const upperArm = 1 - THREE.MathUtils.smoothstep(v, 790, 813);
      const edgeCoverage = 1 - upperArm * (1 - insideCoverage);
      colours.push(1, 1, 1, onFloor ? 1 : topCoverage * edgeCoverage);
      weights.push(shape.w, shape.wd);
      for (const centreRow of [903, 875, 840]) {
        const rowDistance = (v - centreRow) / 18;
        const finger = onFloor ? 0 : Math.exp(-rowDistance * rowDistance * 1.5);
        fingerWeights.push(
          finger * THREE.MathUtils.smoothstep(shape.w, 0.45, 0.85),
          finger * THREE.MathUtils.smoothstep(shape.w, 0.72, 0.98),
        );
      }
      depths.push(shape.depth);
    }
  }

  for (let ring = 0; ring < rows.length - 1; ring += 1) {
    const base = ring * RING;
    const next = base + RING;
    for (let step = 0; step < RING; step += 1) {
      const nextStep = (step + 1) % RING;
      indices.push(base + step, next + step, next + nextStep);
      indices.push(base + step, next + nextStep, base + nextStep);
    }
  }

  // The two ends are closed, so the arm is a whole volume.  The cap takes
  // the colour and the weights of the ring it closes, or it would sample
  // the pink nose and drag a line out of the arm.
  for (const end of [0, rows.length - 1]) {
    const ring = end * RING;
    let cx = 0;
    let cy = 0;
    let cz = 0;
    let cu = 0;
    let cv = 0;
    let cw = 0;
    let cwd = 0;
    let ca = 0;
    for (let step = 0; step < RING; step += 1) {
      cx += positions[(ring + step) * 3];
      cy += positions[(ring + step) * 3 + 1];
      cz += positions[(ring + step) * 3 + 2];
      cu += uvs[(ring + step) * 2];
      cv += uvs[(ring + step) * 2 + 1];
      cw += weights[(ring + step) * 2];
      cwd += weights[(ring + step) * 2 + 1];
      ca += colours[(ring + step) * 4 + 3];
    }
    const centreIndex = positions.length / 3;
    positions.push(cx / RING, cy / RING, cz / RING);
    uvs.push(cu / RING, cv / RING);
    weights.push(cw / RING, cwd / RING);
    colours.push(1, 1, 1, ca / RING);
    fingerWeights.push(0, 0, 0, 0, 0, 0);
    for (let step = 0; step < RING; step += 1) {
      const nextStep = (step + 1) % RING;
      if (end === 0) indices.push(centreIndex, ring + nextStep, ring + step);
      else indices.push(centreIndex, ring + step, ring + nextStep);
    }
  }

  const geometry = new THREE.BufferGeometry();
  geometry.setAttribute('position', new THREE.Float32BufferAttribute(positions, 3));
  geometry.setAttribute('uv', new THREE.Float32BufferAttribute(uvs, 2));
  geometry.setAttribute('color', new THREE.Float32BufferAttribute(colours, 4));
  geometry.setIndex(indices);
  geometry.computeVertexNormals();
  geometry.computeBoundingSphere();
  return {
    geometry,
    weights: new Float32Array(weights),
    fingerWeights: new Float32Array(fingerWeights),
    rest: new Float32Array(positions),
  };
}

/**
 * Put the new anatomy in the scene.
 *
 * The old arms, paws, fingers, feet and toes are hidden, but they are still
 * there to be solved.
 */
export function createAnatomy(world, { variant = 'reclaim' } = {}) {
  const group = new THREE.Group();
  world.character.add(group);

  const material = new THREE.MeshBasicMaterial({
    map: world.textures.neutral,
    side: THREE.DoubleSide,
  });
  // Draw the arms after the coat, with normal alpha blending. Depth testing
  // keeps the real ball in front when it is pulled away.
  const armMaterial = material.clone();
  armMaterial.vertexColors = true;
  armMaterial.transparent = true;
  armMaterial.alphaToCoverage = false;
  armMaterial.alphaTest = 0.005;
  armMaterial.depthTest = true;
  armMaterial.depthWrite = true;
  armMaterial.forceSinglePass = true;

  const arms = {};
  for (const side of [-1, 1]) {
    const outline = side < 0 ? LEFT_ARM_OUTLINE : RIGHT_ARM_OUTLINE;
    const built = loft(outline, side, armProfile, false);
    const mesh = new THREE.Mesh(built.geometry, armMaterial);
    mesh.frustumCulled = false;
    mesh.renderOrder = 4;
    group.add(mesh);
    const fingerSamples = [0, 1, 2].map(finger => {
      const indices = [];
      const colour = built.geometry.getAttribute('color');
      for (let index = 0; index < colour.count; index += 1) {
        if (built.fingerWeights[index * 6 + finger * 2 + 1] > 0.55 && colour.getW(index) > 0.98) {
          indices.push(index);
        }
      }
      const stride = Math.max(1, Math.ceil(indices.length / 100));
      return indices.filter((_, index) => index % stride === 0);
    });
    arms[side] = {
      mesh,
      weights: built.weights,
      fingerWeights: built.fingerWeights,
      rest: built.geometry.getAttribute('position').array.slice(),
      fingerRest: null,
      pawRest: null,
      fingerSamples,
      contacts: [0, 1, 2].map(() => ({
        gap: null,
        correction: 0,
        pressure: 0,
        point: new THREE.Vector3(),
        normal: new THREE.Vector3(),
      })),
    };
  }

  const feet = {};
  for (const side of [-1, 1]) {
    const outline = side < 0 ? LEFT_FOOT_OUTLINE : RIGHT_FOOT_OUTLINE;
    const built = loft(outline, side, footProfile, true);
    const mesh = new THREE.Mesh(built.geometry, material);
    mesh.frustumCulled = false;
    group.add(mesh);
    feet[side] = { mesh };
  }

  // The old arms, paws, fingers, feet and toes are hidden, but the solver
  // still moves them and the new hands follow the same movement.
  for (const [name, entry] of world.objects) {
    if (/^(arm|paw|finger|foot|toe)_/.test(name)) entry.mesh.visible = false;
  }

  // The body is reshaped once, and the coat of hair over it is moved by
  // the same amounts, so the hair stays on the animal.
  const bodyGeometry = world.objects.get('body')?.mesh?.geometry;
  const coatGeometry = world.objects.get('coat')?.mesh?.geometry;
  reshapeBody(bodyGeometry, coatGeometry);

  /**
   * Follow the solver's paws.
   *
   * The arms do not turn: they are carried, more at the wrist than at the
   * shoulder, so the arm never stretches into a long strip.  When the paw
   * reaches down, the elbow follows a little more so the shoulder does not
   * tear away from the body.
   */
  let release = 0;
  let relaxedFingers = 0;
  const contact = { meanPressure: 0, active: false };

  function update(crouch = 0, armMode = 'hold', dt = 0, reaching = null) {
    // Moving behind the ball preserves the projected silhouette. On taking
    // the ball the depth changes immediately, and on holding it returns
    // smoothly to the contact position.
    const released = armMode === 'rest' || armMode === 'miss';
    release = released ? 1 : release * Math.exp(-15 * dt);
    relaxedFingers += ((released ? 1 : 0) - relaxedFingers) * (1 - Math.exp(-12 * dt));
    const ball = world.objects.get('ball')?.mesh;
    const radius = world.manifest?.constants?.ballRadius || 0.2101;
    const holding = Boolean(ball) && (armMode === 'hold' || armMode === 'lift');
    const scale = world.character.scale;
    let pressureSum = 0;
    contact.active = holding;
    for (const side of [-1, 1]) {
      const arm = arms[side];
      const solver = world.objects.get(`paw_${side}`);
      if (!solver) continue;
      const moved = solver.mesh.position;
      const wristReach = reaching ? reaching[String(side)] || 0 : 0;
      const start = PAW_START[String(side)];
      const delta = moved.clone().sub(start);
      const fingers = [0, 1, 2].map(index => world.objects.get(`finger_${side}_${index}`)?.mesh || null);
      if (!arm.fingerRest && fingers.every(Boolean)) {
        arm.pawRest = moved.clone();
        arm.fingerRest = fingers.map(finger => ({
          position: finger.position.clone(),
          inverseRotation: finger.quaternion.clone().invert(),
        }));
      }
      const joints = arm.fingerRest ? fingers.map((finger, index) => {
        const base = arm.fingerRest[index];
        const displacement = finger.position.clone().sub(base.position).sub(moved.clone().sub(arm.pawRest));
        if (displacement.length() > 0.055) displacement.setLength(0.055);
        const turn = finger.quaternion.clone().multiply(base.inverseRotation);
        turn.slerp(new THREE.Quaternion(), 0.65);
        const matrix = new THREE.Matrix3().setFromMatrix4(new THREE.Matrix4().makeRotationFromQuaternion(turn));
        return { base: base.position, displacement, matrix: matrix.elements };
      }) : [];
      const position = arm.mesh.geometry.getAttribute('position');
      const weights = arm.weights;
      const rest = arm.rest;
      for (let index = 0; index < position.count; index += 1) {
        const w = weights[index * 2];
        const wd = weights[index * 2 + 1];
        const restX = rest[index * 3];
        let horizontalWeight = THREE.MathUtils.clamp((0.58 - side * restX) / 0.39, 0, 1);
        if (delta.x * side < 0) horizontalWeight = Math.max(0.20, horizontalWeight);
        if (released && wristReach > 0.001) {
          // Carry both edges of each lower-arm ring together as it reaches,
          // while leaving the upper shoulder mostly anchored to the body.
          const armFollow = 0.12 + 0.88 * wd;
          const reachBlend = THREE.MathUtils.smoothstep(wristReach, 0.05, 0.75);
          horizontalWeight += (armFollow - horizontalWeight) * reachBlend;
        }
        let verticalWeight = 0.48 * horizontalWeight + 0.52 * wd;
        if (released && wristReach > 0.001 && delta.z > 0) {
          const outerElbow = (1 - w) * wd;
          const reachBlend = THREE.MathUtils.smoothstep(wristReach, 0.05, 0.75);
          verticalWeight -= 0.35 * outerElbow * reachBlend;
        }
        const shoulderWeight = (1 - w) * (1 - 0.55 * wd);
        const chestWeight = THREE.MathUtils.smoothstep(rest[index * 3 + 2], 0.05, 0.85);
        let x = restX + delta.x * horizontalWeight;
        let oldY = rest[index * 3 + 1] + delta.y * horizontalWeight;
        let z = rest[index * 3 + 2] + delta.z * verticalWeight - crouch * shoulderWeight * chestWeight;
        for (let finger = 0; finger < joints.length; finger += 1) {
          const rootWeight = arm.fingerWeights[index * 6 + finger * 2];
          const tipWeight = arm.fingerWeights[index * 6 + finger * 2 + 1];
          if (rootWeight < 0.005 && tipWeight < 0.005) continue;
          const joint = joints[finger];
          const rx = restX - joint.base.x;
          const ry = rest[index * 3 + 1] - joint.base.y;
          const rz = rest[index * 3 + 2] - joint.base.z;
          const m = joint.matrix;
          const tipX = THREE.MathUtils.clamp(m[0] * rx + m[3] * ry + m[6] * rz - rx, -0.025, 0.025);
          const tipY = THREE.MathUtils.clamp(m[1] * rx + m[4] * ry + m[7] * rz - ry, -0.025, 0.025);
          const tipZ = THREE.MathUtils.clamp(m[2] * rx + m[5] * ry + m[8] * rz - rz, -0.025, 0.025);
          const rootGain = 0.55 * (1 - 0.70 * relaxedFingers);
          const tipGain = 0.45 * (1 - 0.80 * relaxedFingers);
          x += rootWeight * joint.displacement.x * rootGain + tipWeight * tipX * tipGain;
          oldY += rootWeight * joint.displacement.y * rootGain + tipWeight * tipY * tipGain;
          z += rootWeight * joint.displacement.z * rootGain + tipWeight * tipZ * tipGain;
          if (finger === 2) {
            x -= side * tipWeight * relaxedFingers * 0.006;
            z += tipWeight * relaxedFingers * 0.006;
          }
        }
        // Turn the palm and its connected wrist towards the offered ball.
        // The influence fades up the forearm so the shoulder stays full.
        if (wristReach > 0.001 && released) {
          const wristWeight = THREE.MathUtils.smoothstep(w, 0.52, 0.98);
          const angle = side * 1.28 * wristReach * wristWeight;
          const cosine = Math.cos(angle);
          const sine = Math.sin(angle);
          const wristX = x - moved.x;
          const wristZ = z - moved.z;
          x = moved.x + cosine * wristX + sine * wristZ;
          z = moved.z - sine * wristX + cosine * wristZ;
        }
        const depthOffset = oldY + 0.55;
        const safeY = 0.5 * (oldY - 0.55 + Math.sqrt(depthOffset * depthOffset + 0.08 * 0.08));
        const y = oldY + (safeY - oldY) * release;
        const projectionScale = (6 + y) / (6 + oldY);
        x *= projectionScale;
        z = CAMERA_Z + (z - CAMERA_Z) * projectionScale;
        position.setXYZ(index, x, y, z);
      }

      // Test small, individual pad regions after all pose and breathing
      // transforms. Each correction is bounded and only moves the paw.
      for (let finger = 0; finger < 3; finger += 1) {
        const pad = arm.contacts[finger];
        let bestGap = Infinity;
        let bestDistance = Infinity;
        let bestX = 0;
        let bestY = 0;
        let bestZ = 0;
        if (holding) {
          for (const sample of arm.fingerSamples[finger]) {
            const x = position.getX(sample) * scale.x - ball.position.x;
            const y = position.getY(sample) * scale.y - ball.position.y;
            const z = position.getZ(sample) * scale.z - ball.position.z;
            const distance = Math.hypot(x, y, z);
            const gap = distance - radius;
            if (Math.abs(gap) < bestDistance && distance > 1e-6) {
              bestDistance = Math.abs(gap);
              bestGap = gap;
              bestX = x / distance;
              bestY = y / distance;
              bestZ = z / distance;
            }
          }
        }
        pad.gap = Number.isFinite(bestGap) ? bestGap : null;
        pad.correction = contactStep(bestGap, pad.correction, dt, holding);
        pad.pressure = contactPressure(bestGap, pad.correction, holding);
        if (pad.gap !== null) {
          const targetNormal = new THREE.Vector3(bestX, bestY, bestZ);
          if (pad.normal.lengthSq() < 1e-8) pad.normal.copy(targetNormal);
          else pad.normal.lerp(targetNormal, 1 - Math.exp(-14 * Math.min(dt, 0.05))).normalize();
          pad.point.copy(ball.position).addScaledVector(targetNormal, radius + bestGap + pad.correction);
        }
        pressureSum += pad.pressure;
      }

      if (holding) {
        for (let index = 0; index < position.count; index += 1) {
          let dx = 0;
          let dy = 0;
          let dz = 0;
          for (let finger = 0; finger < 3; finger += 1) {
            const weight = arm.fingerWeights[index * 6 + finger * 2 + 1];
            if (weight < 0.005) continue;
            const pad = arm.contacts[finger];
            const amount = weight * pad.correction;
            dx += pad.normal.x * amount / scale.x;
            dy += pad.normal.y * amount / scale.y;
            dz += pad.normal.z * amount / scale.z;
            if (variant !== 'grip' && pad.pressure > 0) {
              // Spread the pad sideways along the surface rather than
              // lifting an already touching point away from the sphere.
              const along = THREE.MathUtils.clamp((position.getZ(index) * scale.z - pad.point.z) / 0.06, -1, 1);
              const spread = weight * pad.pressure * along * 0.0035;
              dx += pad.normal.z * spread / scale.x;
              dz -= pad.normal.x * spread / scale.z;
            }
          }
          position.setXYZ(index, position.getX(index) + dx, position.getY(index) + dy, position.getZ(index) + dz);
        }
      }
      position.needsUpdate = true;
    }
    contact.meanPressure = pressureSum / 6;
    if (world.deform?.uContactTips) {
      const tips = world.deform.uContactTips.value;
      for (const [sideIndex, side] of [-1, 1].entries()) {
        arms[side].contacts.forEach((pad, finger) => {
          tips[sideIndex * 3 + finger].set(pad.point.x, pad.point.z, variant === 'grip' ? 0 : pad.pressure);
        });
      }
    }
  }

  function contactSnapshot() {
    const side = value => arms[value].contacts.map(pad => ({
      gapR: pad.gap === null ? null : pad.gap / (world.manifest?.constants?.ballRadius || 0.2101),
      correctionR: pad.correction / (world.manifest?.constants?.ballRadius || 0.2101),
      pressure: pad.pressure,
    }));
    return { active: contact.active, meanPressure: contact.meanPressure, left: side(-1), right: side(1) };
  }

  return { group, arms, feet, update, material, contact, contactSnapshot };
}
