/**
 * The public command contract of the player.
 *
 * `window.Snowdrop.command(action, value)` is the only entry point a host
 * (WebView bridge, serial link, future screen) needs. Every action is
 * validated here before it reaches the state machine, so an unknown host
 * can not push the pet into a broken state: a rejected call returns false
 * and changes nothing.
 *
 *   look   integer -12..12   turn to a rendered view, 0 is the front view
 *   greet  -                 high five
 *   play   -                 play with the ball
 *   sleep  -                 fall asleep in the nest
 *   wake   -                 sit back up holding the ball
 *   chime  -                 ring the wind chime, wakes the pet
 *   quiet  boolean           clean mode, no on screen controls
 *   mute   boolean           sound on or off
 */

import { ANGLE_MAX, ANGLE_MIN } from './state.js';

export const ACTION_NAMES = Object.freeze([
  'look',
  'greet',
  'play',
  'sleep',
  'wake',
  'chime',
  'quiet',
  'mute',
]);

const SPECS = Object.freeze({
  look: Object.freeze({ kind: 'integer', min: ANGLE_MIN, max: ANGLE_MAX }),
  greet: Object.freeze({ kind: 'none' }),
  play: Object.freeze({ kind: 'none' }),
  sleep: Object.freeze({ kind: 'none' }),
  wake: Object.freeze({ kind: 'none' }),
  chime: Object.freeze({ kind: 'none' }),
  quiet: Object.freeze({ kind: 'boolean' }),
  mute: Object.freeze({ kind: 'boolean' }),
});

/**
 * Validate a command.
 *
 * @param {unknown} action
 * @param {unknown} value
 * @returns {{ ok: boolean, action?: string, value?: unknown, reason?: string }}
 */
export function parseCommand(action, value) {
  if (typeof action !== 'string') return { ok: false, reason: 'invalid-action' };
  const spec = SPECS[action];
  if (!spec) return { ok: false, reason: 'unknown-action' };

  if (spec.kind === 'none') {
    if (value === undefined || value === null) return { ok: true, action, value: undefined };
    return { ok: false, reason: 'unexpected-value' };
  }
  if (spec.kind === 'integer') {
    if (typeof value !== 'number' || !Number.isInteger(value)) {
      return { ok: false, reason: 'not-an-integer' };
    }
    if (value < spec.min || value > spec.max) return { ok: false, reason: 'out-of-range' };
    return { ok: true, action, value };
  }
  if (spec.kind === 'boolean') {
    if (typeof value !== 'boolean') return { ok: false, reason: 'not-a-boolean' };
    return { ok: true, action, value };
  }
  return { ok: false, reason: 'unknown-action' };
}

/** Human readable contract, reused by the README and the command list. */
export const ACTION_HELP = Object.freeze({
  look: 'look(-12..12) 转动视角，0 回正',
  greet: 'greet() 击掌',
  play: 'play() 玩彩球',
  sleep: 'sleep() 睡觉',
  wake: 'wake() 醒来',
  chime: 'chime() 敲风铃',
  quiet: 'quiet(bool) 纯净模式',
  mute: 'mute(bool) 声音开关',
});
