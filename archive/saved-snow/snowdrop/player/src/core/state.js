/**
 * Pure state machine for the desk pet.
 *
 * The machine owns intent only: which pose the pet holds, where it looks
 * and the two user switches. It never touches the DOM, the clock or the
 * renderer, so every transition is testable in plain Node and the same
 * module can be reused unchanged on the future hardware target.
 *
 * Angles are offsets in whole rendered views: -12 is the leftmost frame,
 * 0 is the front frame and 12 is the rightmost frame.
 */

export const ANGLE_MIN = -12;
export const ANGLE_MAX = 12;
export const FRONT_ANGLE = 0;
export const VIEW_COUNT = ANGLE_MAX - ANGLE_MIN + 1;

export const MODE = Object.freeze({
  IDLE: 'idle',
  GREET: 'greet',
  PLAY: 'play',
  SLEEP: 'sleep',
  WAKE: 'wake',
});

export function clampAngle(value) {
  if (!Number.isFinite(value)) return FRONT_ANGLE;
  return Math.min(ANGLE_MAX, Math.max(ANGLE_MIN, Math.round(value)));
}

/** Frame key for an angle offset, matching the rendered frames/00..24.png. */
export function frameKeyForAngle(angle) {
  return String(clampAngle(angle) + 12).padStart(2, '0');
}

/**
 * The pose intent of a state.
 *
 * Two states with the same intent show the same thing, so the runtime can
 * skip re-staging a sequence. The angle only matters while the pet rests,
 * because an action always plays its own front facing frames.
 */
export function intentOf(state) {
  if (state.mode === MODE.IDLE) return `idle:${state.angle}`;
  return state.mode;
}

function sameState(left, right) {
  return (
    left.mode === right.mode &&
    left.angle === right.angle &&
    left.quiet === right.quiet &&
    left.muted === right.muted &&
    left.sequence === right.sequence
  );
}

/**
 * Create the state machine.
 *
 * `dispatch` returns `{ accepted, reason }`; a rejected action never
 * changes the state, so a bad value coming from an unknown host can not
 * corrupt the pet.
 */
export function createStateMachine({ initial = {} } = {}) {
  let state = Object.freeze({
    mode: MODE.IDLE,
    angle: FRONT_ANGLE,
    quiet: false,
    muted: true,
    sequence: null,
    ...initial,
  });
  const listeners = new Set();

  function publish(next) {
    if (sameState(next, state)) return;
    state = Object.freeze(next);
    for (const listener of listeners) listener(state);
  }

  function settle() {
    if (state.mode === MODE.IDLE && state.sequence === null) return { accepted: true };
    publish({ ...state, mode: MODE.IDLE, sequence: null });
    return { accepted: true };
  }

  function wake() {
    publish({ ...state, mode: MODE.WAKE, sequence: 'wake' });
    return { accepted: true };
  }

  function dispatch(action, value) {
    switch (action) {
      case 'look': {
        const angle = clampAngle(value);
        if (state.mode === MODE.SLEEP) {
          // The pet keeps sleeping, but the angle is remembered so the
          // pet can look that way again once it wakes up.
          publish({ ...state, angle });
          return { accepted: true };
        }
        publish({ ...state, angle, mode: MODE.IDLE, sequence: null });
        return { accepted: true };
      }
      case 'greet': {
        if (state.mode === MODE.SLEEP) return wake();
        publish({ ...state, mode: MODE.GREET, sequence: 'greet' });
        return { accepted: true };
      }
      case 'play': {
        if (state.mode === MODE.SLEEP) return wake();
        publish({ ...state, mode: MODE.PLAY, sequence: 'play' });
        return { accepted: true };
      }
      case 'sleep': {
        publish({ ...state, mode: MODE.SLEEP, sequence: 'sleep' });
        return { accepted: true };
      }
      case 'wake': {
        if (state.mode !== MODE.SLEEP && state.mode !== MODE.WAKE) return { accepted: true };
        return wake();
      }
      case 'chime': {
        if (state.mode === MODE.SLEEP) return wake();
        return { accepted: true };
      }
      case 'quiet': {
        publish({ ...state, quiet: Boolean(value) });
        return { accepted: true };
      }
      case 'mute': {
        publish({ ...state, muted: Boolean(value) });
        return { accepted: true };
      }
      case 'settle': {
        return settle();
      }
      default:
        return { accepted: false, reason: 'unknown-action' };
    }
  }

  return {
    getState: () => state,
    dispatch,
    subscribe(listener) {
      listeners.add(listener);
      return () => listeners.delete(listener);
    },
  };
}
