/**
 * Input mapping: keyboard shortcuts and touch gestures.
 *
 * Both routes end in the same validated commands, so a keyboard user and a
 * touch user drive exactly the same state machine. The module owns no
 * timers of its own except one long press timer, which is always cleared
 * when a gesture ends, the window loses focus, or the page is hidden.
 */

import { ANGLE_MAX, ANGLE_MIN } from './state.js';
import { commandForHotspot, hitTest } from './hotspots.js';

/** A drag across the full width of the stage covers every rendered view. */
const SWEEP = ANGLE_MAX - ANGLE_MIN;
const DRAG_THRESHOLD_PX = 8;
const TAP_MAX_MS = 700;
const LONG_PRESS_MS = 620;

/**
 * Keyboard shortcuts.
 *
 * `command` bindings are sent through the validated command path. `local`
 * bindings are handled by the shell because they are not part of the
 * public pet contract.
 */
export const KEY_BINDINGS = Object.freeze({
  arrowleft: Object.freeze({
    label: '向左看',
    kind: 'command',
    run: (state, event) => ['look', Math.max(ANGLE_MIN, state.angle - (event && event.shiftKey ? 4 : 1))],
  }),
  arrowright: Object.freeze({
    label: '向右看',
    kind: 'command',
    run: (state, event) => ['look', Math.min(ANGLE_MAX, state.angle + (event && event.shiftKey ? 4 : 1))],
  }),
  home: Object.freeze({ label: '回正', kind: 'command', run: () => ['look', 0] }),
  g: Object.freeze({ label: '打招呼', kind: 'command', run: () => ['greet'] }),
  p: Object.freeze({ label: '玩彩球', kind: 'command', run: () => ['play'] }),
  s: Object.freeze({ label: '睡觉', kind: 'command', run: () => ['sleep'] }),
  w: Object.freeze({ label: '醒来', kind: 'command', run: () => ['wake'] }),
  c: Object.freeze({ label: '敲风铃', kind: 'command', run: () => ['chime'] }),
  m: Object.freeze({ label: '声音开关', kind: 'command', run: (state) => ['mute', !state.muted] }),
  q: Object.freeze({ label: '纯净模式', kind: 'command', run: (state) => ['quiet', !state.quiet] }),
  f: Object.freeze({ label: '全屏', kind: 'local', run: () => ['fullscreen'] }),
  h: Object.freeze({ label: '操作提示', kind: 'local', run: () => ['hint'] }),
  escape: Object.freeze({ label: '退出纯净模式', kind: 'local', run: () => ['escape'] }),
});

/** Keys that must never reach the pet while a control has focus. */
const TYPING_KEYS = new Set(['Enter', 'Space', 'Tab']);

/**
 * Resolve a keyboard event to a binding.
 *
 * @param {KeyboardEvent} event
 * @returns {{ id: string, kind: string, label: string, run: Function } | null}
 */
export function resolveKey(event) {
  if (!event || typeof event.key !== 'string') return null;
  if (event.ctrlKey || event.metaKey || event.altKey) return null;
  const target = event.target;
  if (target && (target.isContentEditable || /^(input|textarea|select)$/i.test(target.tagName || ''))) {
    return null;
  }
  const key = event.key.toLowerCase();
  const binding = KEY_BINDINGS[key];
  if (!binding) return null;
  if (TYPING_KEYS.has(event.key) && key !== 'escape') return null;
  return { id: key, ...binding };
}

/**
 * Map a drag to an angle offset.
 *
 * @param {number} startAngle angle at the moment the drag began
 * @param {number} dx horizontal travel in CSS pixels
 * @param {number} width width of the stage in CSS pixels
 * @returns {number} angle offset within the allowed range
 */
export function angleFromDrag(startAngle, dx, width) {
  if (!Number.isFinite(width) || width <= 0) return startAngle;
  const raw = startAngle + (dx / width) * SWEEP;
  return Math.min(ANGLE_MAX, Math.max(ANGLE_MIN, Math.round(raw)));
}

/**
 * Decide whether a pointer release counts as a tap.
 *
 * @param {{ moved: boolean, elapsed: number }} gesture
 * @returns {boolean}
 */
export function isTap(gesture) {
  return Boolean(gesture) && !gesture.moved && gesture.elapsed <= TAP_MAX_MS;
}

/**
 * Wire pointer and keyboard input to the command layer.
 *
 * @param {{
 *   surface: HTMLElement,
 *   getState: () => object,
 *   dispatch: (action: string, value?: unknown) => boolean,
 *   getBall: () => [number, number] | null,
 *   onLocal: (id: string) => void,
 *   onActivity: () => void,
 *   onHotspot?: (hotspot: string) => void,
 * }} options
 */
export function createInputController({
  surface,
  getState,
  dispatch,
  getBall,
  getFrame = () => null,
  onLocal,
  onActivity,
  onHotspot = () => {},
}) {
  let gesture = null;
  let longPressTimer = 0;

  function clearLongPress() {
    if (longPressTimer) {
      clearTimeout(longPressTimer);
      longPressTimer = 0;
    }
  }

  function normalisedPoint(event) {
    const bounds = surface.getBoundingClientRect();
    if (!bounds.width || !bounds.height) return null;
    return {
      x: (event.clientX - bounds.left) / bounds.width,
      y: (event.clientY - bounds.top) / bounds.height,
    };
  }

  function handlePointerDown(event) {
    if (!event.isPrimary) return;
    const state = getState();
    gesture = {
      id: event.pointerId,
      x: event.clientX,
      y: event.clientY,
      angle: state.angle,
      moved: false,
      startedAt: performance.now(),
    };
    onActivity();
    clearLongPress();
    longPressTimer = setTimeout(() => {
      longPressTimer = 0;
      if (gesture && !gesture.moved) {
        gesture.moved = true;
        onLocal('longpress');
      }
    }, LONG_PRESS_MS);
    try {
      surface.setPointerCapture(event.pointerId);
    } catch {
      // Capture is a nicety, the gesture still works without it.
    }
  }

  function handlePointerMove(event) {
    if (!gesture || gesture.id !== event.pointerId) return;
    const dx = event.clientX - gesture.x;
    const dy = event.clientY - gesture.y;
    if (!gesture.moved && Math.hypot(dx, dy) >= DRAG_THRESHOLD_PX) {
      gesture.moved = true;
      clearLongPress();
    }
    if (!gesture.moved) return;
    onActivity();
    const bounds = surface.getBoundingClientRect();
    dispatch('look', angleFromDrag(gesture.angle, dx, bounds.width));
  }

  function handlePointerUp(event) {
    if (!gesture || gesture.id !== event.pointerId) return;
    const current = gesture;
    gesture = null;
    clearLongPress();
    if (!isTap({ moved: current.moved, elapsed: performance.now() - current.startedAt })) return;
    const point = normalisedPoint(event);
    if (!point) return;
    const hotspot = hitTest(point.x, point.y, { ball: getBall(), frame: getFrame() });
    if (!hotspot) return;
    const state = getState();
    const action = commandForHotspot(hotspot, state.mode === 'sleep');
    if (action && dispatch(action)) onHotspot(hotspot);
  }

  function cancelGesture() {
    gesture = null;
    clearLongPress();
  }

  function handleKeyDown(event) {
    const binding = resolveKey(event);
    if (!binding) return;
    event.preventDefault();
    onActivity();
    if (binding.kind === 'local') {
      onLocal(binding.run(getState(), event)[0]);
      return;
    }
    const [action, value] = binding.run(getState(), event);
    dispatch(action, value);
  }

  function handleBlur() {
    cancelGesture();
  }

  surface.addEventListener('pointerdown', handlePointerDown);
  surface.addEventListener('pointermove', handlePointerMove);
  surface.addEventListener('pointerup', handlePointerUp);
  surface.addEventListener('pointercancel', cancelGesture);
  surface.addEventListener('lostpointercapture', cancelGesture);
  window.addEventListener('keydown', handleKeyDown);
  window.addEventListener('blur', handleBlur);

  return {
    destroy() {
      cancelGesture();
      surface.removeEventListener('pointerdown', handlePointerDown);
      surface.removeEventListener('pointermove', handlePointerMove);
      surface.removeEventListener('pointerup', handlePointerUp);
      surface.removeEventListener('pointercancel', cancelGesture);
      surface.removeEventListener('lostpointercapture', cancelGesture);
      window.removeEventListener('keydown', handleKeyDown);
      window.removeEventListener('blur', handleBlur);
    },
  };
}
