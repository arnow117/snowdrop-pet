/**
 * The play: taking the ball away, dropping it, picking it up, and missing.
 *
 * The ball is the only ball.  When a pointer takes hold of it, it follows
 * the pointer at once and cannot be carried out of the frame; the paw that
 * is in the way steps aside and the shoulder lets go.  When the pointer
 * lets go, the ball falls, and if it comes near the animal again a paw
 * reaches out, closes on it and lifts it back to where it was held.  If
 * the ball is taken while the paw is reaching, the paw closes on nothing.
 */

import * as THREE from 'three';

const GRAVITY = 5.4;
const FLOOR_FRICTION = 2.2;
const BOUNCE = 0.34;
const REACH_TRIGGER_X = 0.46;
const REACH_TRIGGER_Z = 0.62;
const REACH_TIME = 0.24;
const LIFT_TIME = 0.55;
const HOLD_SPEED = 7.0;

const DRAG_LIMIT_X = 0.90;
const DRAG_MIN_Z = 0.21;
const DRAG_MAX_Z = 1.86;
const CLICK_SLOP = 0.02;

export function createInteraction(world, character, canvas) {
  const constants = world.manifest.constants;
  const ballEntry = world.objects.get('ball');
  const ball = ballEntry.mesh;
  const holdCentre = new THREE.Vector3().fromArray(constants.ballCentre);
  const tiltCentre = new THREE.Vector3().fromArray(constants.ballTiltCentre);
  const radius = constants.ballRadius;

  const raycaster = new THREE.Raycaster();
  const pointer = new THREE.Vector2();
  const dragPlane = new THREE.Plane();
  const dragOffset = new THREE.Vector3();
  const velocity = new THREE.Vector3();
  const scratch = new THREE.Vector3();

  const state = {
    mode: 'hold',
    velocity,
    pointerId: null,
    takenDuringReach: false,
    greeted: 0,
    dragDistance: 0,
    reachTime: 0,
    liftTime: 0,
    previousMode: 'hold',
    dropped: false,
    liftFrom: new THREE.Vector3(),
    gripPoint: new THREE.Vector3(),
    greetPoint: new THREE.Vector3(0, -1, 1.2),
  };

  ball.position.copy(holdCentre);
  ball.quaternion.identity();

  function setPointer(event) {
    const rect = canvas.getBoundingClientRect();
    pointer.x = ((event.clientX - rect.left) / rect.width) * 2 - 1;
    pointer.y = -((event.clientY - rect.top) / rect.height) * 2 + 1;
    raycaster.setFromCamera(pointer, world.camera);
  }

  function hitsBall() {
    return raycaster.intersectObject(ball, false).length > 0;
  }

  function hitsCharacter() {
    const meshes = [world.objects.get('body'), world.objects.get('coat')]
      .map(entry => entry && entry.mesh)
      .filter(Boolean);
    if (!meshes.length) return false;
    return raycaster.intersectObjects(meshes, false).length > 0;
  }

  function onPointerDown(event) {
    if (state.pointerId !== null) return;
    setPointer(event);
    if (!hitsBall()) {
      if (hitsCharacter()) {
        // A pat on the animal: it looks up at the hand and answers.
        state.greeted = 1.2;
        state.greetPoint.copy(raycaster.ray.at(6.0, new THREE.Vector3()));
      }
      return;
    }
    state.pointerId = event.pointerId;
    state.previousMode = state.mode;
    // If the ball was taken while the paw was on its way to it, the paw
    // will close on nothing.
    state.takenDuringReach = state.mode === 'reach' || state.mode === 'lift';
    state.dragDistance = 0;
    // The ball is dragged on a plane across the view, through where it is
    // now, so it keeps its distance and follows the pointer at once.
    dragPlane.setFromNormalAndCoplanarPoint(
      world.camera.getWorldDirection(scratch).clone(),
      ball.position,
    );
    const hit = raycaster.ray.intersectPlane(dragPlane, scratch);
    if (hit) dragOffset.copy(ball.position).sub(hit);
    else dragOffset.set(0, 0, 0);
    velocity.set(0, 0, 0);
    state.mode = 'drag';
    canvas.setPointerCapture?.(event.pointerId);
  }

  function onPointerMove(event) {
    if (state.pointerId !== event.pointerId) return;
    setPointer(event);
    const hit = raycaster.ray.intersectPlane(dragPlane, scratch);
    if (!hit) return;
    const next = hit.clone().add(dragOffset);
    // The ball cannot be carried out of the frame or lost behind the paw.
    next.x = THREE.MathUtils.clamp(next.x, -DRAG_LIMIT_X, DRAG_LIMIT_X);
    next.z = THREE.MathUtils.clamp(next.z, DRAG_MIN_Z, DRAG_MAX_Z);
    next.y = THREE.MathUtils.clamp(next.y, -1.2, 0.6);
    const delta = next.clone().sub(ball.position);
    const distance = delta.length();
    state.dragDistance += distance;
    if (distance > 1e-6) {
      // The ball rolls as it is carried, so the stripes turn with it.
      const axis = new THREE.Vector3(delta.z, 0, -delta.x);
      if (axis.lengthSq() > 1e-8) {
        axis.normalize();
        ball.quaternion.premultiply(
          new THREE.Quaternion().setFromAxisAngle(axis, distance / radius),
        );
      }
    }
    ball.position.copy(next);
  }

  function onPointerUp(event) {
    if (state.pointerId !== event.pointerId) return;
    state.pointerId = null;
    canvas.releasePointerCapture?.(event.pointerId);
    if (state.mode !== 'drag') return;
    state.takenDuringReach = false;
    if (state.dragDistance < CLICK_SLOP) {
      // A tap that never moved the ball leaves everything as it was: a
      // ball that was falling keeps falling, a paw that was reaching
      // keeps reaching, and a ball lying at the feet stays there.
      state.mode = state.previousMode;
      state.gripPoint.copy(ball.position);
      return;
    }
    velocity.set(0, 0, 0);
    state.dropped = true;
    state.mode = 'fall';
  }

  canvas.addEventListener('pointerdown', onPointerDown);
  canvas.addEventListener('pointermove', onPointerMove);
  canvas.addEventListener('pointerup', onPointerUp);
  canvas.addEventListener('pointercancel', onPointerUp);
  canvas.addEventListener('lostpointercapture', onPointerUp);

  /** How far the ball has been taken from the place it was held. */
  function displacement() {
    return ball.position.clone().sub(holdCentre);
  }

  /** Where the ball belongs when it is held: the guard slide is a smooth one. */
  function holdTarget() {
    const guard = Math.min(1, Math.abs(character.state.guardTilt) / 0.2);
    return holdCentre.clone().lerp(tiltCentre, guard);
  }

  function update(dt) {
    if (state.greeted > 0) state.greeted = Math.max(0, state.greeted - dt);
    // A pat gets an answer in every state, not only while the ball is
    // held: the head comes up and the eyes go to the hand.
    const greet = Math.min(1, state.greeted / 0.7);
    const greetTilt = greet * 0.1;
    const greetPitch = greet * 0.15;
    const greetGaze = greet > 0.02;

    // --- drag ------------------------------------------------------------
    if (state.mode === 'drag') {
      const drag = displacement();
      const side = drag.x >= 0 ? 1 : -1;
      const amount = Math.min(0.34, Math.abs(drag.x) * 1.75);
      character.setArms({
        mode: state.takenDuringReach ? 'miss' : 'rest',
        grip: 0,
        yield: amount,
        yieldSide: side,
        centre: ball.position,
        radius,
      });
      character.setGaze(greetGaze ? state.greetPoint : ball.position);
      character.setTilt(
        side * Math.min(0.16, Math.abs(drag.x) * 0.42) + greetTilt,
        0.03 + greetPitch,
      );
      return;
    }

    // --- fall ------------------------------------------------------------
    if (state.mode === 'fall') {
      velocity.z -= GRAVITY * dt;
      ball.position.addScaledVector(velocity, dt);
      const floor = radius;
      if (ball.position.z < floor) {
        ball.position.z = floor;
        if (velocity.z < -0.25) velocity.z = -velocity.z * BOUNCE;
        else velocity.z = 0;
        const friction = Math.exp(-FLOOR_FRICTION * dt);
        velocity.x *= friction;
        velocity.y *= friction;
      }
      // The ball has landed when it is on the floor and has stopped
      // moving; on the first frame after a release it is still in the air
      // and must not be counted as settled.
      const settled =
        ball.position.z <= floor + 0.002 && velocity.length() < 0.6;
      const near = Math.abs(ball.position.x) < REACH_TRIGGER_X && ball.position.z < REACH_TRIGGER_Z;
      character.setArms({
        mode: 'rest',
        grip: 0,
        yield: 0,
        centre: ball.position,
        radius,
      });
      character.setGaze(greetGaze ? state.greetPoint : ball.position);
      character.setTilt(greetTilt, greetPitch);
      if (settled && near) {
        state.mode = 'reach';
        state.reachTime = 0;
        state.dropped = false;
        state.gripPoint.copy(ball.position);
      } else if (settled) {
        state.mode = 'idle';
      }
      return;
    }

    // --- reach -----------------------------------------------------------
    if (state.mode === 'reach') {
      state.reachTime += dt;
      character.setArms({
        mode: 'reach',
        grip: 0,
        yield: 0,
        centre: state.gripPoint,
        radius,
        reachProgress: Math.min(1, state.reachTime / REACH_TIME),
      });
      character.setGaze(greetGaze ? state.greetPoint : state.gripPoint);
      character.setTilt(0.05 + greetTilt, 0.05 + greetPitch);
      if (state.reachTime >= REACH_TIME) {
        state.mode = 'lift';
        state.liftTime = 0;
        state.liftFrom.copy(ball.position);
      }
      return;
    }

    // --- lift ------------------------------------------------------------
    if (state.mode === 'lift') {
      state.liftTime += dt;
      const t = Math.min(1, state.liftTime / LIFT_TIME);
      // A smooth curve, so the ball is not snatched.
      const ease = t * t * (3 - 2 * t);
      const target = holdTarget();
      ball.position.copy(state.liftFrom).lerp(target, ease);
      const arc = Math.sin(t * Math.PI) * 0.05;
      ball.position.z += arc;
      character.setArms({
        mode: 'lift',
        grip: 1,
        yield: 0,
        centre: ball.position,
        radius,
      });
      character.setGaze(greetGaze ? state.greetPoint : ball.position);
      character.setTilt(greetTilt, greetPitch);
      if (t >= 1) {
        state.mode = 'hold';
        velocity.set(0, 0, 0);
      }
      return;
    }

    // --- idle ------------------------------------------------------------
    if (state.mode === 'idle') {
      const near = Math.abs(ball.position.x) < REACH_TRIGGER_X && ball.position.z < REACH_TRIGGER_Z;
      character.setArms({
        mode: 'rest',
        grip: 0,
        yield: 0,
        centre: ball.position,
        radius,
      });
      character.setGaze(greetGaze ? state.greetPoint : ball.position);
      character.setTilt(greetTilt, greetPitch);
      // A ball that was simply left at the feet stays there; only a ball
      // that was brought back is picked up again.
      if (near && state.dropped) {
        state.mode = 'reach';
        state.reachTime = 0;
        state.dropped = false;
        state.gripPoint.copy(ball.position);
      }
      return;
    }

    // --- hold ------------------------------------------------------------
    // The ball sits in the paws, and slides over when the animal leans its
    // head over it.
    const target = holdTarget();
    ball.position.lerp(target, Math.min(1, dt * HOLD_SPEED));
    character.setArms({
      mode: 'hold',
      grip: 1,
      yield: 0,
      centre: ball.position,
      radius,
    });
    // A pat gets an answer: the head comes up and the eyes go to the hand.
    character.setTilt(
      character.state.guardTilt + greetTilt,
      character.state.guardPitch + greetPitch,
    );
    character.setGaze(
      greetGaze ? state.greetPoint : target.clone().setZ(target.z + 0.45),
    );
  }

  return {
    state,
    update,
    get mode() {
      return state.mode;
    },
  };
}
