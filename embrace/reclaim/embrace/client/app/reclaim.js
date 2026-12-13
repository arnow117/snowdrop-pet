import * as THREE from 'three';

const ELIGIBLE = new Set(['hold', 'lift', 'reach']);
const MOVE_THRESHOLD = 0.10;
const MAX_REACH = 0.43;

function smooth(value) {
  const t = THREE.MathUtils.clamp(value, 0, 1);
  return t * t * (3 - 2 * t);
}

/**
 * Observes the existing pointer controller without owning the ball.
 * A gesture is eligible only when it began while the pet was holding or
 * reaching for the toy, and a genuine displacement has occurred.
 */
export function createReclaim({ interaction, character, ball, canvas, enabled }) {
  const state = {
    phase: 'idle',
    side: 0,
    amount: 0,
    feeling: 0,
    squint: 0,
    attempts: 0,
    fast: false,
    elapsed: 0,
  };
  let session = null;
  let hasGone = false;
  let reachDuration = 0.55;
  let lastPosition = ball.position.clone();
  let lastTime = 0;
  let observedGreeting = 0;
  const target = new THREE.Vector3();

  function clear() {
    state.phase = 'idle';
    state.side = 0;
    state.amount = 0;
    state.feeling = 0;
    state.squint = 0;
    state.elapsed = 0;
    hasGone = false;
    character.setReclaim(null);
  }

  function start() {
    if (!enabled || !session || !session.eligible || session.triggered) return;
    session.triggered = true;
    state.attempts += 1;
    state.phase = 'look';
    state.elapsed = 0;
    state.side = ball.position.x < -0.04 ? -1 : 1;
    state.fast = session.maxSpeed > 1.4;
    reachDuration = state.fast ? 0.34 : 0.55;
  }

  function observeMotion(event) {
    if (!enabled || !session || interaction.state.pointerId !== event.pointerId) return;
    const now = Number.isFinite(event.timeStamp) ? event.timeStamp : 0;
    const elapsed = Math.max(0.008, (now - lastTime) / 1000);
    const speed = ball.position.distanceTo(lastPosition) / elapsed;
    session.maxSpeed = Math.max(session.maxSpeed, speed);
    lastPosition.copy(ball.position);
    lastTime = now;
    if (
      interaction.state.dragDistance >= MOVE_THRESHOLD &&
      ball.position.distanceTo(session.startPosition) >= MOVE_THRESHOLD
    ) start();
    if (session.triggered && speed > 1.4 && state.phase === 'look') {
      state.fast = true;
      reachDuration = 0.34;
    }
  }

  function pointerDown(event) {
    if (!enabled) return;
    if (interaction.state.pointerId !== event.pointerId) {
      if (interaction.state.greeted > observedGreeting + 0.05 && state.phase !== 'idle') clear();
      return;
    }
    const eligible = ELIGIBLE.has(interaction.state.previousMode);
    if (!eligible) clear();
    session = {
      pointerId: event.pointerId,
      eligible,
      triggered: false,
      maxSpeed: 0,
      startPosition: ball.position.clone(),
    };
    lastPosition.copy(ball.position);
    lastTime = Number.isFinite(event.timeStamp) ? event.timeStamp : 0;
  }

  function pointerEnd(event) {
    if (!session || session.pointerId !== event.pointerId) return;
    if (
      interaction.state.dragDistance >= MOVE_THRESHOLD &&
      ball.position.distanceTo(session.startPosition) >= MOVE_THRESHOLD
    ) start();
    session = null;
  }

  canvas.addEventListener('pointerdown', pointerDown);
  canvas.addEventListener('pointermove', observeMotion);
  canvas.addEventListener('pointerup', pointerEnd);
  canvas.addEventListener('pointercancel', pointerEnd);

  function update(dt) {
    observedGreeting = interaction.state.greeted;
    if (!enabled || state.phase === 'idle') return;
    const mode = interaction.state.mode;
    if (mode === 'hold' || mode === 'lift' || mode === 'reach') {
      clear();
      return;
    }
    const origin = character.state.holdCentre;
    const distance = ball.position.distanceTo(origin);
    if (distance > 0.20) hasGone = true;
    if (hasGone && mode === 'drag' && distance < 0.10) {
      clear();
      return;
    }
    if (ball.position.x < -0.045) state.side = -1;
    else if (ball.position.x > 0.045) state.side = 1;

    state.elapsed += dt;
    const lookEnd = 0.08;
    const reachEnd = lookEnd + reachDuration;
    const pauseEnd = reachEnd + 0.16;
    const curlEnd = pauseEnd + 0.30;
    const poutEnd = curlEnd + 0.58;
    const peekEnd = poutEnd + 0.42;
    const finish = peekEnd + 0.34;
    const t = state.elapsed;
    let attempt = 0;
    let curl = 0;
    let feeling = 0;
    let glanceAway = 0;
    if (t < lookEnd) {
      state.phase = 'look';
    } else if (t < reachEnd) {
      state.phase = 'reach';
      const progress = (t - lookEnd) / reachDuration;
      attempt = smooth(progress / 0.32) * (1 - smooth((progress - 0.68) / 0.32) * 0.45);
    } else if (t < pauseEnd) {
      state.phase = 'pause';
      attempt = 0.55 * (1 - smooth((t - reachEnd) / (pauseEnd - reachEnd)));
    } else if (t < curlEnd) {
      state.phase = 'empty';
      curl = Math.sin(Math.PI * (t - pauseEnd) / (curlEnd - pauseEnd));
      feeling = 0.28 * smooth((t - pauseEnd) / (curlEnd - pauseEnd));
    } else if (t < poutEnd) {
      state.phase = 'pout';
      feeling = 0.28 + 0.72 * smooth((t - curlEnd) / 0.20);
      glanceAway = smooth((t - curlEnd) / 0.20);
    } else if (t < peekEnd) {
      state.phase = 'peek';
      feeling = 1 - 0.25 * smooth((t - poutEnd) / (peekEnd - poutEnd));
      // Turn back to the toy, hold that glance briefly, then look up.
      glanceAway = 1 - smooth((t - poutEnd) / 0.14);
    } else if (t < finish) {
      state.phase = 'recover';
      feeling = 0.75 * (1 - smooth((t - peekEnd) / (finish - peekEnd)));
    } else {
      clear();
      return;
    }

    const side = state.side || 1;
    const rest = new THREE.Vector3(side * 0.19, -0.5, 0.545);
    target.set(
      ball.position.x - side * 0.23,
      rest.y,
      THREE.MathUtils.clamp(ball.position.z - 0.08, rest.z - 0.20, rest.z + 0.24),
    );
    target.sub(rest);
    if (target.length() > MAX_REACH) target.setLength(MAX_REACH);
    target.add(rest);
    state.amount = attempt;
    state.feeling = feeling;
    state.squint = 0.30 * feeling;
    const yaw = side * (0.14 * attempt - 0.12 * feeling * glanceAway + 0.075 * feeling * (1 - glanceAway));
    character.setReclaim({ side, amount: attempt, curl, feeling, squint: state.squint, yaw, target });
    if (glanceAway > 0) {
      const away = ball.position.clone().lerp(new THREE.Vector3(-side * 0.45, -1.0, 0.83), glanceAway);
      character.setGaze(away);
    } else if (state.phase === 'recover') {
      const up = smooth((t - peekEnd) / (finish - peekEnd));
      character.setGaze(ball.position.clone().lerp(new THREE.Vector3(0, -1.0, 1.25), up));
    }
    character.setTilt(
      character.state.tiltTarget + side * 0.065 * attempt - side * 0.105 * feeling,
      character.state.pitchTarget + 0.05 * attempt + 0.075 * feeling,
    );
  }

  return { state, update, clear };
}
