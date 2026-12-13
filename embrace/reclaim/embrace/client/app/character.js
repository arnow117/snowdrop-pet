/**
 * The rig: the head, the arms, the blink and the gaze.
 *
 * The body is one continuous mesh and the coat of hair is another, and the
 * two are bent the same way the .blend bends them, by a weight that ramps
 * up the neck.  The parts of the head ride on a pivot and follow it, and
 * the arms are drawn from the shoulder to the paw, so the forearm can
 * never come away from the hand.
 *
 * The paws have two homes: the ball, when the ball is held or lifted, and
 * a resting place in front of the chest.  Everything in between is a
 * bounded step away from the resting place, so the arms never stretch out
 * of reach when the ball is somewhere else.
 */

import * as THREE from 'three';

import { createAnatomy } from './anatomy.js';

const ARM_SMOOTHING = 9.0;

/** The paw that cups the ball, and the fingers that press its edge. */
export function limbPose(side, centre, radius, sweep, rise) {
  const palm = centre.clone().add(new THREE.Vector3(side * 0.228, -0.045, -0.07));
  const fingers = [];
  for (let index = 0; index < 3; index += 1) {
    const s = sweep[index];
    const r = rise[index];
    const normal = new THREE.Vector3(
      side * Math.cos(s) * Math.cos(r),
      -Math.sin(s) * Math.cos(r),
      Math.sin(r),
    ).normalize();
    const tangent = new THREE.Vector3(
      -side * Math.sin(s) * Math.cos(r),
      -Math.cos(s) * Math.cos(r),
      0,
    ).normalize();
    const sideAxis = new THREE.Vector3().crossVectors(normal, tangent).normalize();
    fingers.push({
      position: centre.clone().addScaledVector(normal, radius - 0.008),
      normal,
      tangent,
      sideAxis,
    });
  }
  return { palm, fingers };
}

/**
 * The guarding pose: the left paw comes up under the ball and holds it
 * from the lower left, and the right paw closes around it from outside.
 * It is the pose the animal leans into when it guards the ball.
 */
export function tiltLimbPose(side, centre, radius, sweep, rise) {
  const palm = centre.clone().add(
    side < 0
      ? new THREE.Vector3(-0.183, -0.06, -0.136)
      : new THREE.Vector3(0.219, -0.056, -0.059),
  );
  const fingers = [];
  for (let index = 0; index < 3; index += 1) {
    const s = side < 0 ? sweep[index] + 0.22 : sweep[index];
    const r = side < 0 ? rise[index] - 0.34 : rise[index];
    const normal = new THREE.Vector3(
      side * Math.cos(s) * Math.cos(r),
      -Math.sin(s) * Math.cos(r),
      Math.sin(r),
    ).normalize();
    const tangent = new THREE.Vector3(
      -side * Math.sin(s) * Math.cos(r),
      -Math.cos(s) * Math.cos(r),
      0,
    ).normalize();
    const sideAxis = new THREE.Vector3().crossVectors(normal, tangent).normalize();
    fingers.push({
      position: centre.clone().addScaledVector(normal, radius - 0.008),
      normal,
      tangent,
      sideAxis,
    });
  }
  return { palm, fingers };
}

/** Mix two paw poses, so the guard can come in and go out smoothly. */
function blendPose(first, second, amount) {
  const fingers = first.fingers.map((finger, index) => {
    const other = second.fingers[index];
    const normal = finger.normal.clone().lerp(other.normal, amount).normalize();
    const tangent = finger.tangent.clone().lerp(other.tangent, amount).normalize();
    return {
      position: finger.position.clone().lerp(other.position, amount),
      normal,
      tangent,
      sideAxis: new THREE.Vector3().crossVectors(normal, tangent).normalize(),
    };
  });
  return { palm: first.palm.clone().lerp(second.palm, amount), fingers };
}

/** The resting place of a paw, in front of the chest and out of the way. */
export function restingPaw(side) {
  return new THREE.Vector3(side * 0.19, -0.5, 0.545);
}

/**
 * Where a finger sits when it has curled into the paw instead of the ball.
 *
 * The three are stacked along the height and pushed forward, so they read
 * as three fingers rather than one line across.  The root of each is
 * buried in the palm and turned towards the front, and no finger is ever
 * further from the palm than a finger's length.
 */
function curledFinger(palm, normal, side, index) {
  return palm
    .clone()
    .add(new THREE.Vector3(-side * 0.032, -0.04, (index - 1) * 0.041))
    .addScaledVector(normal, 0.004);
}

/** The direction a curled finger runs in, with the tip turned inwards. */
const CURL_TANGENT = new THREE.Vector3(-0.82, -0.56, 0.09);

export function createCharacter(world, { variant = 'reclaim' } = {}) {
  const constants = world.manifest.constants;
  const objects = world.objects;
  const pivot = new THREE.Vector3().fromArray(constants.headPivot);
  const sweep = constants.fingerSweep;
  const rise = constants.fingerRise;
  const holdCentre = new THREE.Vector3().fromArray(constants.ballCentre);

  // The real hands and feet are built here.  The old pink capsules are
  // hidden and kept, because the solver still moves them and the new hands
  // follow the same movements.
  const anatomy = createAnatomy(world, { variant });

  // --- the head ----------------------------------------------------------
  // The parts of the head keep the world place they were built in and are
  // carried by a pivot, so they follow the head exactly once.
  const headGroup = world.groups.head;
  headGroup.position.copy(pivot);
  headGroup.updateMatrixWorld(true);
  const headInverse = new THREE.Matrix4().copy(headGroup.matrixWorld).invert();
  for (const child of headGroup.children) {
    const worldMatrix = child.matrix.clone();
    child.matrix.copy(headInverse).multiply(worldMatrix);
    child.matrix.decompose(child.position, child.quaternion, child.scale);
  }

  // --- the arms ----------------------------------------------------------
  const arms = {};
  for (const side of [-1, 1]) {
    const key = String(side);
    const armMesh = objects.get(`arm_${side}`)?.mesh || null;
    arms[side] = {
      side,
      arm: armMesh,
      paw: objects.get(`paw_${side}`)?.mesh || null,
      fingers: [0, 1, 2].map(index => objects.get(`finger_${side}_${index}`)?.mesh || null),
      shoulder: new THREE.Vector3().fromArray(constants.shoulder[key]),
      restLength: constants.arms ? constants.arms[key].restLength : 0.693,
      // The arm keeps the way it was built, so the fur on it does not
      // roll about when the paw moves.
      restQuaternion: armMesh ? armMesh.quaternion.clone() : new THREE.Quaternion(),
      restDirection: new THREE.Vector3(0, 0, 1),
      palm: restingPaw(side),
      fingers3: [0, 1, 2].map(() => ({
        position: new THREE.Vector3(),
        normal: new THREE.Vector3(0, -1, 0),
        tangent: new THREE.Vector3(1, 0, 0),
        sideAxis: new THREE.Vector3(0, 0, 1),
      })),
    };
    const hold = limbPose(side, holdCentre, constants.ballRadius, sweep, rise);
    arms[side].restDirection = hold.palm.clone().sub(arms[side].shoulder).normalize();
  }

  // --- the eyes ----------------------------------------------------------
  // The bead is where the photograph put the eye.  The pupil and the
  // glint were exported without a place of their own, so they are put on
  // the bead here.
  const eyes = (constants.eyes || []).map(entry => {
    const eyeMesh = objects.get(`eye_${entry.side}`)?.mesh || null;
    const pupilMesh = objects.get(`pupil_${entry.side}`)?.mesh || null;
    const glintMesh = objects.get(`glint_${entry.side}`)?.mesh || null;
    const lidMesh = objects.get(`lid_${entry.side}`)?.mesh || null;
    const centre = new THREE.Vector3().fromArray(entry.centre);
    const normal = new THREE.Vector3().fromArray(entry.normal);
    const radius = entry.radius;
    // The bead's own place, in the head's frame.
    const local = eyeMesh ? eyeMesh.position.clone() : centre.clone();
    if (pupilMesh) {
      pupilMesh.position.copy(local).addScaledVector(normal, radius * 0.62);
    }
    if (glintMesh) {
      glintMesh.position
        .copy(local)
        .addScaledVector(normal, radius * 0.86);
      glintMesh.position.x -= radius * 0.34;
      glintMesh.position.z += radius * 0.30;
    }
    if (lidMesh) {
      lidMesh.position.copy(local);
      lidMesh.visible = false;
    }
    return {
      side: entry.side,
      centre,
      normal,
      radius,
      local,
      eye: eyeMesh,
      pupil: pupilMesh,
      glint: glintMesh,
      lid: lidMesh,
      pupilRest: pupilMesh ? pupilMesh.position.clone() : new THREE.Vector3(),
      glintRest: glintMesh ? glintMesh.position.clone() : new THREE.Vector3(),
      baseScale: eyeMesh ? eyeMesh.scale.clone() : new THREE.Vector3(1, 1, 1),
      basePupilScale: pupilMesh ? pupilMesh.scale.clone() : new THREE.Vector3(1, 1, 1),
      baseGlintScale: glintMesh ? glintMesh.scale.clone() : new THREE.Vector3(1, 1, 1),
      offset: new THREE.Vector3(),
    };
  });

  const state = {
    tilt: 0,
    pitch: 0,
    tiltTarget: 0,
    pitchTarget: 0,
    blink: 0,
    guardTilt: 0,
    guardPitch: 0,
    guard: 0,
    reachProgress: 0,
    gaze: new THREE.Vector3(0, -1, 0.1),
    armMode: 'hold',
    holdCentre: holdCentre.clone(),
    ballCentre: holdCentre.clone(),
    ballRadius: constants.ballRadius,
    grip: 1,
    yieldAmount: 0,
    yieldSide: 1,
    reclaim: null,
  };

  const reclaimReach = { '-1': 0, 1: 0 };
  const reclaimHuddle = { '-1': 0, 1: 0 };
  const reclaimTarget = {
    '-1': restingPaw(-1),
    1: restingPaw(1),
  };
  const earAxis = new THREE.Vector3(0, 1, 0);
  const earTurn = new THREE.Quaternion();
  const ears = [-1, 1].map(side => {
    const mesh = objects.get(`ear_${side}`)?.mesh;
    return mesh ? { side, mesh, rest: mesh.quaternion.clone() } : null;
  }).filter(Boolean);

  let blinkTimer = 2.4;
  let blinkPhase = -1;
  let guardTimer = 6.5;
  let guardPhase = -1;
  let headYaw = 0;

  /**
   * Where a paw wants to be, and where its fingers want to be.
   *
   * Only the hold and the lift put the paw on the ball.  Everything else
   * starts from the resting place and takes a bounded step towards it.
   */
  function armTarget(side) {
    const radius = state.ballRadius;
    const rest = restingPaw(side);
    const mode = state.armMode;
    let palm;
    let fingers;

    if (mode === 'hold' || mode === 'lift') {
      // The ball is held, and the guard leans the paws into the ball.
      const hold = limbPose(side, state.ballCentre, radius, sweep, rise);
      const guard = tiltLimbPose(side, state.ballCentre, radius, sweep, rise);
      const pose = blendPose(hold, guard, state.guard);
      palm = pose.palm;
      fingers = pose.fingers;
    } else if (mode === 'reach') {
      // The paw goes to the side of the ball with the fingers on its edge,
      // and they close as the paw arrives.  The paw can only travel so far
      // from where it rests.
      const target = limbPose(side, state.ballCentre, radius, sweep, rise);
      const towards = target.palm.clone().sub(rest);
      const distance = towards.length();
      const step = Math.min(distance, 0.34);
      palm = rest.clone().add(
        distance > 1e-6 ? towards.multiplyScalar(step / distance) : towards,
      );
      const shift = palm.clone().sub(target.palm);
      const open = 0.05 * (1 - state.reachProgress);
      fingers = target.fingers.map(finger => ({
        ...finger,
        position: finger.position.clone().add(shift).addScaledVector(finger.normal, open),
      }));
    } else {
      // The paw rests in front of the chest, and the fingers are curled
      // with their roots towards the arm and their tips turned in.
      palm = rest.clone();
      const tangent = CURL_TANGENT.clone().multiplyScalar(side).normalize();
      const normal = new THREE.Vector3(0, -1, 0).projectOnPlane(tangent).normalize();
      fingers = [];
      for (let index = 0; index < 3; index += 1) {
        fingers.push({
          position: curledFinger(palm, normal, side, index),
          normal,
          tangent: tangent.clone(),
          sideAxis: new THREE.Vector3().crossVectors(normal, tangent).normalize(),
        });
      }
    }

    // The paw that is in the way gives way, a little and no more; the
    // other one only settles down.  The fingers follow the palm and never
    // travel on their own.
    if (state.yieldAmount > 0.001) {
      const amount = Math.min(0.08, state.yieldAmount);
      if (side === state.yieldSide) {
        palm = palm.add(new THREE.Vector3(side * amount, 0, Math.min(0.048, amount * 0.6)));
      } else {
        palm = palm.add(new THREE.Vector3(0, 0, -0.015));
      }
      fingers = fingers.map((finger, fingerIndex) => ({
        ...finger,
        position: curledFinger(palm, finger.normal, side, fingerIndex),
      }));
    } else if (state.grip < 0.999 && mode !== 'reach') {
      fingers = fingers.map((finger, fingerIndex) => ({
        ...finger,
        position: curledFinger(palm, finger.normal, side, fingerIndex),
      }));
    }

    const reachingBack = reclaimReach[String(side)];
    if ((mode === 'rest' || mode === 'miss') && reachingBack > 0.001) {
      const before = palm.clone();
      palm.lerp(reclaimTarget[String(side)], reachingBack);
      const movement = palm.clone().sub(before);
      fingers = fingers.map((finger, index) => ({
        ...finger,
        position: finger.position.clone().add(movement).add(new THREE.Vector3(
          -side * (state.reclaim?.curl || 0) * (0.008 + index * 0.003),
          0,
          (index - 1) * (state.reclaim?.curl || 0) * 0.008,
        )),
      }));
    }
    const huddle = reclaimHuddle[String(side)];
    if ((mode === 'rest' || mode === 'miss') && huddle > 0.001) {
      const before = palm.clone();
      palm.lerp(new THREE.Vector3(side * 0.125, -0.50, 0.625), huddle * 0.85);
      const movement = palm.clone().sub(before);
      const curl = state.reclaim?.curl || 0;
      fingers = fingers.map((finger, index) => ({
        ...finger,
        position: finger.position.clone().add(movement).add(new THREE.Vector3(
          -side * curl * (0.008 + index * 0.004),
          0,
          (index - 1) * curl * 0.008,
        )),
      }));
    }

    return { palm, fingers };
  }

  let crouch = 0;
  let tissue = 0;
  let tissueVelocity = 0;

  function placeArms(dt) {
    // While the ball is being lifted the paws have to keep up with it.
    const rate = state.armMode === 'lift' ? 20 : ARM_SMOOTHING;
    const k = 1 - Math.exp(-rate * dt);
    for (const side of [-1, 1]) {
      const arm = arms[side];
      if (!arm.arm || !arm.paw) continue;
      const target = armTarget(side);

      arm.palm.lerp(target.palm, k);
      arm.paw.position.copy(arm.palm);
      arm.paw.quaternion.identity();
      for (let index = 0; index < arm.fingers.length; index += 1) {
        const mesh = arm.fingers[index];
        if (!mesh) continue;
        const current = arm.fingers3[index];
        const wanted = target.fingers[index];
        // Each finger closes at a slightly different rate while its root
        // remains part of the same continuous paw.
        const fingerRate = rate * (0.86 + 0.09 * index);
        const fingerEase = 1 - Math.exp(-fingerRate * dt);
        current.position.lerp(wanted.position, fingerEase);
        current.normal.lerp(wanted.normal, fingerEase).normalize();
        current.tangent.lerp(wanted.tangent, fingerEase).normalize();
        current.sideAxis.crossVectors(current.normal, current.tangent).normalize();
        mesh.position.copy(current.position);
        mesh.quaternion.setFromRotationMatrix(
          new THREE.Matrix4().makeBasis(current.tangent, current.sideAxis, current.normal),
        );
      }

      // The forearm is drawn from the shoulder to the paw.  It keeps the
      // way it was built and is turned by the smallest turn that reaches
      // the paw, so the fur on it never rolls about.
      const shoulder = arm.shoulder.clone();
      if (state.yieldAmount > 0.001) {
        // The shoulder lets go and falls back.
        shoulder.y += 0.045 * state.yieldAmount;
        shoulder.z -= 0.02 * state.yieldAmount;
      }
      const direction = arm.palm.clone().sub(shoulder);
      if (direction.lengthSq() > 1e-8) {
        const delta = new THREE.Quaternion().setFromUnitVectors(
          arm.restDirection,
          direction.clone().normalize(),
        );
        arm.arm.quaternion.copy(arm.restQuaternion).premultiply(delta);
      }
      arm.arm.position.copy(shoulder).add(arm.palm).multiplyScalar(0.5);
      const stretch = (direction.length() / 2 + 0.07) / (arm.restLength / 2 + 0.07);
      arm.arm.scale.set(1, 1, stretch);
    }
    // The body follows a low reach without pulling the feet off the floor.
    // A lifted ball returns the body and shoulders gradually to rest.
    const reaching = state.armMode === 'reach' || state.armMode === 'lift';
    const crouchTarget = reaching
      ? 0.085 * THREE.MathUtils.clamp((holdCentre.z - state.ballCentre.z) * 2.8, 0, 1)
      : 0;
    const crouchRate = state.armMode === 'lift' ? 20 : 9;
    crouch += (crouchTarget - crouch) * (1 - Math.exp(-crouchRate * dt));
    world.deform.uCrouch.value = crouch;
    const holding = state.armMode === 'hold' || state.armMode === 'lift';
    world.deform.uBallGrip.value = holding ? 1 : 0;
    let tissueTarget = holding
      ? THREE.MathUtils.smoothstep(state.ballCentre.z, 0.34, 0.58)
      : 0;
    if (variant !== 'grip' && holding) {
      tissueTarget *= 0.68 + 0.32 * anatomy.contact.meanPressure;
    }
    const springStep = Math.min(dt, 0.05);
    tissueVelocity += ((tissueTarget - tissue) * 110 - tissueVelocity * 18) * springStep;
    tissue = THREE.MathUtils.clamp(tissue + tissueVelocity * springStep, -0.10, 1);
    world.deform.uTissueContact.value = tissue;
    world.deform.uCheekContact.value = Math.max(0, tissue) * state.guard;
    const moodDroop = (state.reclaim?.feeling || 0) * 0.070;
    world.deform.uMoodDroop.value = moodDroop;
    headGroup.position.z = pivot.z - crouch - moodDroop;
    anatomy.update(crouch + moodDroop * 0.55, state.armMode, dt, reclaimReach);
  }

  /**
   * Move the eyes: a blink squashes them, and a look moves the bead.
   *
   * The pupil cannot be seen on its own, so the bead and the glint are
   * what carry the gaze, and they move a little way towards the thing
   * being looked at.
   */
  function placeEyes(dt) {
    const visualBlink = Math.max(state.blink, state.reclaim?.squint || 0);
    world.deform.uBlink.value = visualBlink;
    // The eyes live in the head's own frame, so a look has to be turned
    // into that frame before it is applied.
    const intoHead = headGroup.quaternion.clone().invert();
    const ease = 1 - Math.exp(-7 * dt);
    for (const eye of eyes) {
      if (!eye.eye) continue;
      const toTarget = state.gaze.clone().sub(eye.centre);
      // Only the part of the look that lies across the eye can show.
      const across = toTarget.clone().addScaledVector(eye.normal, -toTarget.dot(eye.normal));
      if (across.lengthSq() < 1e-8) across.set(0, 0, 0);
      across.normalize();
      const wanted = across.multiplyScalar(0.0105);
      wanted.x = THREE.MathUtils.clamp(wanted.x, -0.01, 0.01);
      wanted.z = THREE.MathUtils.clamp(wanted.z, -0.006, 0.006);
      eye.offset.lerp(wanted.applyQuaternion(intoHead), ease);

      eye.eye.position.copy(eye.local).add(eye.offset);
      if (eye.pupil) eye.pupil.position.copy(eye.pupilRest).add(eye.offset);
      if (eye.glint) eye.glint.position.copy(eye.glintRest).add(eye.offset);

      // A blink: the eye is squashed down to a slit, and the glint goes
      // out before the eye is closed.
      const squash = 1 - 0.92 * visualBlink;
      eye.eye.scale.set(eye.baseScale.x, eye.baseScale.y, eye.baseScale.z * squash);
      if (eye.pupil) {
        eye.pupil.position.z = eye.eye.position.z + (eye.pupilRest.z - eye.local.z) * squash;
        eye.pupil.scale.set(
          eye.basePupilScale.x,
          eye.basePupilScale.y,
          eye.basePupilScale.z * squash,
        );
      }
      if (eye.glint) {
        eye.glint.position.z = eye.eye.position.z + (eye.glintRest.z - eye.local.z) * squash;
        const glintFade = 1 - THREE.MathUtils.smoothstep(visualBlink, 0.18, 0.64);
        eye.glint.scale.set(
          eye.baseGlintScale.x * glintFade,
          eye.baseGlintScale.y * glintFade,
          eye.baseGlintScale.z * squash * glintFade,
        );
        eye.glint.visible = glintFade > 0.01;
      }
      // The lid is a spare part; the eye closes by squashing.
      if (eye.lid) eye.lid.visible = false;
    }
  }

  placeArms(1);
  placeEyes(1);

  return {
    state,
    eyes,
    pivot,

    /** The autonomous life: breathing, blinking and the odd guard tilt. */
    update(dt, time) {
      // A breath, small enough to be felt rather than seen.
      const breath = Math.sin(time * 1.35) * 0.0045 + Math.sin(time * 0.62) * 0.002;
      world.character.scale.set(1 + breath * 0.6, 1 + breath * 0.6, 1 - breath * 0.8);

      // A blink every few seconds, and the odd tilt over the ball.
      blinkTimer -= dt;
      if (blinkTimer <= 0 && blinkPhase < 0) {
        blinkPhase = 0;
        blinkTimer = 3.2 + Math.random() * 3.4;
      }
      if (blinkPhase >= 0) {
        blinkPhase += dt;
        const close = 0.12;
        if (blinkPhase < close) state.blink = blinkPhase / close;
        else if (blinkPhase < close * 2) state.blink = 1 - (blinkPhase - close) / close;
        else {
          state.blink = 0;
          blinkPhase = -1;
        }
      }

      guardTimer -= dt;
      if (guardTimer <= 0 && guardPhase < 0) {
        guardPhase = 0;
        guardTimer = 7.5 + Math.random() * 5;
      }
      if (guardPhase >= 0) {
        guardPhase += dt;
        const length = 2.1;
        if (guardPhase < length) {
          const curve = Math.sin((guardPhase / length) * Math.PI);
          state.guardTilt = curve * 0.2;
          state.guardPitch = curve * 0.07;
        } else {
          state.guardTilt = 0;
          state.guardPitch = 0;
          guardPhase = -1;
        }
      }
      // How far the guard has come in, so the paws can lean into the ball
      // with it.
      state.guard = Math.min(1, Math.abs(state.guardTilt) / 0.2);

      // The head eases into its new angle, so it never snaps straight.
      const headEase = 1 - Math.exp(-6 * dt);
      state.tilt += (state.tiltTarget - state.tilt) * headEase;
      state.pitch += (state.pitchTarget - state.pitch) * headEase;
      const response = state.reclaim;
      for (const side of [-1, 1]) {
        const desired = response && response.side === side ? response.amount : 0;
        const key = String(side);
        if (response && response.side === side) reclaimTarget[key].copy(response.target);
        reclaimReach[key] += (desired - reclaimReach[key]) * (1 - Math.exp(-8 * dt));
        const desiredHuddle = response ? response.feeling : 0;
        const huddleRate = response && response.side === side ? 8 : 5;
        reclaimHuddle[key] += (desiredHuddle - reclaimHuddle[key]) * (1 - Math.exp(-huddleRate * dt));
      }
      const lean = response ? response.side * 0.025 * response.amount : 0;
      world.deform.uReachLean.value = lean;
      headGroup.position.x = pivot.x + lean;
      for (const ear of ears) {
        const droop = response ? response.feeling * 0.19 : 0;
        earTurn.setFromAxisAngle(earAxis, ear.side * droop);
        ear.mesh.quaternion.copy(ear.rest).multiply(earTurn);
      }
      world.deform.uTiltAngle.value = state.tilt;
      world.deform.uTiltPitch.value = state.pitch;
      const wantedYaw = response ? response.yaw : 0;
      headYaw += (wantedYaw - headYaw) * (1 - Math.exp(-7 * dt));
      world.deform.uHeadYaw.value = headYaw;
      headGroup.quaternion.setFromEuler(new THREE.Euler(state.pitch, state.tilt, headYaw, 'XYZ'));

      placeArms(dt);
      placeEyes(dt);
    },

    /** Ask for the head's tilt; it eases there rather than snapping. */
    setTilt(angle, pitch) {
      state.tiltTarget = angle;
      state.pitchTarget = pitch;
    },

    setGaze(point) {
      state.gaze.copy(point);
    },

    setReclaim(response) {
      state.reclaim = response;
    },

    setArms(options) {
      if (options.mode !== undefined) state.armMode = options.mode;
      if (options.centre) state.ballCentre.copy(options.centre);
      if (options.radius !== undefined) state.ballRadius = options.radius;
      if (options.grip !== undefined) state.grip = options.grip;
      if (options.yield !== undefined) state.yieldAmount = options.yield;
      if (options.yieldSide !== undefined) state.yieldSide = options.yieldSide;
      if (options.reachProgress !== undefined) state.reachProgress = options.reachProgress;
    },

    get tilt() {
      return state.tilt;
    },

    get blink() {
      return Math.max(state.blink, state.reclaim?.squint || 0);
    },

    reclaimPose() {
      return { left: reclaimReach['-1'], right: reclaimReach['1'] };
    },

    /** Where the two paws are now, so the shadows can follow them. */
    paws() {
      return [-1, 1].map(side => (arms[side].paw ? arms[side].paw.position : null));
    },

    /** The new hands and feet. */
    anatomy,
  };
}
