/**
 * The player shell.
 *
 * Wires the pure core (state machine, command contract, input mapping) to
 * the frame renderer and the sound engine, and exposes the small public
 * surface a WebView or a future screen can drive:
 *
 *   window.Snowdrop.command(action, value)
 *   window.Snowdrop.getState()
 *
 * There is no network listener, no storage and no external interface.
 */

import { ACTION_NAMES, parseCommand } from './core/actions.js';
import { MODE, createStateMachine, frameKeyForAngle, intentOf } from './core/state.js';
import { createInputController } from './core/input.js';
import { createRenderer } from './render/renderer.js';
import { createChime } from './audio/chime.js';

/** The chrome fades away after this much stillness. */
const CHROME_IDLE_MS = 6000;
/** The opening hint stays for this long, or until the first touch. */
const HINT_LIFETIME_MS = 8000;
/** Idle time before the pet starts to breathe. */
const IDLE_BREATH_DELAY_MS = 3000;
/** Blinks are spaced randomly inside this window. */
const BLINK_MIN_MS = 9000;
const BLINK_MAX_MS = 22000;
/** Chance that a breath cycle ends in a blink. */
const BLINK_CHANCE = 0.28;

/**
 * Frame rates of the rendered sequences.
 *
 * The breathing uses four frames, so two frames per second give a round
 * trip of about three seconds, which is a calm breath and not a flicker.
 */
const HELLO_FPS = 12;
const IDLE_FPS = 2;
const BLINK_FPS = 12;
const NAP_FPS = 8;
const TURN_FPS = 14;
/** How long the wishing pose is held before the pet puts the ball back. */
const WISH_HOLD_MS = 800;

const VERSION = '1.0.0';

function readAssets() {
  const node = document.getElementById('snowdrop-assets');
  if (!node) throw new Error('The asset manifest is missing from the document.');
  return JSON.parse(node.textContent);
}

function restingKeyFor(state) {
  return state.mode === MODE.SLEEP ? 'sleep' : frameKeyForAngle(state.angle);
}

function describe(state) {
  switch (state.mode) {
    case MODE.SLEEP:
      return '小屋里，松鼠抱着彩虹球睡着了。轻点左边的窝或者它自己可以叫醒它。';
    case MODE.GREET:
      return '松鼠举起双爪想和你击掌。';
    case MODE.PLAY:
      return '松鼠拨动着彩虹球。';
    case MODE.WAKE:
      return '松鼠醒了，抱着彩虹球坐起来。';
    default:
      return '小屋里，松鼠抱着彩虹球。左右拖动可以换角度，轻点松鼠击掌，轻点彩球玩球。';
  }
}

export function boot() {
  const assets = readAssets();
  const root = document.getElementById('snowdrop');
  const stage = document.getElementById('snowdrop-stage');
  const canvas = document.getElementById('snowdrop-canvas');
  const chrome = document.getElementById('snowdrop-chrome');
  const hint = document.getElementById('snowdrop-hint');
  const buttons = {
    sound: document.getElementById('snowdrop-sound'),
    fullscreen: document.getElementById('snowdrop-fullscreen'),
    hint: document.getElementById('snowdrop-hint-button'),
    quiet: document.getElementById('snowdrop-quiet'),
  };

  const motionQuery = window.matchMedia('(prefers-reduced-motion: reduce)');
  const reduced = () => motionQuery.matches;

  const machine = createStateMachine();
  const renderer = createRenderer({ canvas, assets, reduced });
  const sound = createChime();

  let lastActivity = performance.now();
  let hintUntil = lastActivity + HINT_LIFETIME_MS;
  let nextBlinkAt = lastActivity + BLINK_MIN_MS + Math.random() * (BLINK_MAX_MS - BLINK_MIN_MS);
  let raf = 0;
  let paused = false;
  let hiddenAt = 0;
  let chromeVisible = true;
  let describedMode = null;
  let observer = null;
  let lastIntent = null;
  let needsRestage = false;

  function motionKeys(name) {
    const motion = assets.motions ? assets.motions[name] : null;
    if (!motion || !motion.frames || !motion.frames.length) return [];
    return motion.frames.map((_, index) => `${name}:${index}`);
  }

  const HELLO = motionKeys('hello');
  const NAP = motionKeys('nap');
  const BLINK = motionKeys('blink');
  const IDLE = motionKeys('idle');
  const CHIME = motionKeys('chime');

  /** Front view, the greeting frames, then the full wishing pose. */
  const GREET_SEGMENTS = [
    { keys: ['12', ...HELLO, 'wish'], fps: HELLO_FPS, holdMs: WISH_HOLD_MS },
    { keys: [...HELLO].reverse().concat('12'), fps: HELLO_FPS },
  ];

  /** The first half of the greeting shows the ball drop and roll away. */
  const ROLL = motionKeys('roll');
  const PLAY_HALF = ROLL.length ? ROLL : HELLO.slice(0, Math.ceil(HELLO.length / 2));
  if (!PLAY_HALF.length) PLAY_HALF.push('wish');
  const PLAY_SEGMENTS = [
    { keys: ['12', ...PLAY_HALF], fps: HELLO_FPS },
    { keys: [...PLAY_HALF].reverse().concat('12'), fps: HELLO_FPS },
  ];

  /** Front view, the falling asleep frames, then the sleeping pose. */
  const NAP_SEGMENTS = [{ keys: ['12', ...NAP, 'sleep'], fps: NAP_FPS }];

  function markActivity() {
    lastActivity = performance.now();
  }

  function settle() {
    machine.dispatch('settle');
  }

  /** The camera path from one view to another, one rendered step at a time. */
  function anglePath(from, to) {
    const start = Number(frameKeyForAngle(from));
    const end = Number(frameKeyForAngle(to));
    const step = end >= start ? 1 : -1;
    const keys = [];
    for (let index = start; index !== end + step; index += step) {
      keys.push(String(index).padStart(2, '0'));
    }
    return keys;
  }

  /** Waking reverses the falling asleep frames from where the pet is now. */
  function wakeKeys(currentKey) {
    const napKeys = NAP_SEGMENTS[0].keys;
    const index = napKeys.indexOf(currentKey);
    if (index < 0) return [currentKey];
    return [...napKeys.slice(0, index + 1)].reverse();
  }

  function stageForState(state) {
    const currentKey = renderer.currentKey();
    renderer.stop();
    const currentAngle = /^\d{2}$/.test(currentKey) ? Number(currentKey) - 12 : 0;
    const turnToFront = currentAngle === 0 ? [] : [
      { keys: anglePath(currentAngle, 0), fps: TURN_FPS },
    ];
    const returnToAngle = state.angle === 0 ? [] : [
      { keys: anglePath(0, state.angle), fps: TURN_FPS },
    ];

    if (state.mode === MODE.SLEEP) {
      renderer.setResting('sleep');
      if (NAP_SEGMENTS[0].keys.length > 1) {
        renderer.playSequence([...turnToFront, ...NAP_SEGMENTS], {
          reducedKey: 'sleep',
          onDone: () => renderer.setResting('sleep'),
        });
      }
      return;
    }

    if (state.mode === MODE.WAKE) {
      renderer.setResting('12');
      const keys = wakeKeys(currentKey);
      const returnPath = /^\d{2}$/.test(currentKey) && currentKey !== '12'
        ? [{ keys: anglePath(currentAngle, state.angle), fps: TURN_FPS }]
        : returnToAngle;
      renderer.playSequence([{ keys, fps: NAP_FPS }, ...returnPath], {
        reducedKey: '12',
        onDone: settle,
      });
      return;
    }

    if (state.mode === MODE.GREET) {
      renderer.setResting('12');
      if (GREET_SEGMENTS[0].keys.length > 1) {
        renderer.playSequence([...turnToFront, ...GREET_SEGMENTS, ...returnToAngle], {
          reducedKey: 'wish',
          onDone: settle,
        });
      } else {
        renderer.setResting('wish');
      }
      return;
    }

    if (state.mode === MODE.PLAY) {
      renderer.setResting('12');
      if (PLAY_SEGMENTS[0].keys.length > 1) {
        renderer.playSequence([...turnToFront, ...PLAY_SEGMENTS, ...returnToAngle], {
          reducedKey: PLAY_HALF[PLAY_HALF.length - 1],
          onDone: settle,
        });
      }
      return;
    }

    // Dragging selects the requested rendered view immediately.
    renderer.setResting(frameKeyForAngle(state.angle));
  }

  function startBreathing() {
    if (!IDLE.length) return;
    renderer.playSequence([{ keys: ['12', ...IDLE], fps: IDLE_FPS }], {
      loop: 'pingpong',
      onCycle: onBreathCycle,
    });
  }

  /**
   * The breath cycle is the only chance for a blink, so the pet blinks at
   * the cycle boundary and the breathing continues afterwards.
   */
  function onBreathCycle() {
    const now = performance.now();
    const overdue = now >= nextBlinkAt;
    if (!overdue && Math.random() > BLINK_CHANCE) return;
    nextBlinkAt = now + BLINK_MIN_MS + Math.random() * (BLINK_MAX_MS - BLINK_MIN_MS);
    if (!BLINK.length) {
      startBreathing();
      return;
    }
    renderer.playSequence(
      [
        { keys: ['12', ...BLINK], fps: BLINK_FPS },
        { keys: [...BLINK].reverse().concat('12'), fps: BLINK_FPS },
      ],
      {
        onDone: () => {
          const state = machine.getState();
          if (state.mode !== MODE.IDLE || state.angle !== 0) return;
          renderer.setResting(restingKeyFor(state));
          startBreathing();
        },
      },
    );
  }

  function syncButtons(state) {
    buttons.sound.setAttribute('aria-pressed', String(!state.muted));
    buttons.sound.setAttribute('aria-label', state.muted ? '打开声音' : '关闭声音');
    buttons.sound.classList.toggle('is-muted', state.muted);
    buttons.quiet.setAttribute('aria-pressed', String(state.quiet));
  }

  machine.subscribe((state) => {
    const intent = intentOf(state);
    if (intent !== lastIntent) {
      lastIntent = intent;
      if (paused) {
        // The page is hidden: remember the intent and play it when the
        // page comes back, so no sequence starts with a negative time.
        needsRestage = true;
      } else {
        stageForState(state);
      }
    }
    sound.setMuted(state.muted);
    syncButtons(state);
    if (state.mode !== describedMode) {
      describedMode = state.mode;
      canvas.setAttribute('aria-label', describe(state));
    }
    if (state.quiet) hideChrome();
  });

  function dispatch(action, value) {
    const parsed = parseCommand(action, value);
    if (!parsed.ok) return false;
    const result = machine.dispatch(parsed.action, parsed.value);
    if (result.accepted) {
      markActivity();
      if (parsed.action === 'chime') {
        sound.chime();
        const state = machine.getState();
        if (state.mode === MODE.IDLE && CHIME.length) {
          const turn = state.angle === 0 ? [] : [
            { keys: anglePath(state.angle, 0), fps: TURN_FPS },
          ];
          const back = state.angle === 0 ? [] : [
            { keys: anglePath(0, state.angle), fps: TURN_FPS },
          ];
          renderer.playSequence([
            ...turn,
            { keys: ['12', ...CHIME, '12'], fps: 10 },
            ...back,
          ], { onDone: () => renderer.setResting(frameKeyForAngle(state.angle)) });
        }
      }
    }
    return result.accepted;
  }

  function ballCentre() {
    const key = renderer.currentKey();
    const frame = (assets.frames || {})[key] || assets[key];
    if (frame && Array.isArray(frame.ball)) return frame.ball;
    const front = (assets.frames || {})['12'];
    if (front && Array.isArray(front.ball)) return front.ball;
    if (assets.sleep && Array.isArray(assets.sleep.ball)) return assets.sleep.ball;
    return null;
  }

  const input = createInputController({
    surface: stage,
    getState: () => machine.getState(),
    dispatch,
    getBall: ballCentre,
    getFrame: () => renderer.currentKey(),
    onActivity: markActivity,
    onLocal: (id) => handleLocal(id),
    onHotspot: (hotspot) => {
      if (hotspot === 'chime') return;
      sound.touch(hotspot === 'head' || hotspot === 'body' ? 'character' : hotspot);
    },
  });

  function showChrome() {
    if (chromeVisible) return;
    chromeVisible = true;
    chrome.classList.remove('is-hidden');
  }

  function hideChrome() {
    if (!chromeVisible) return;
    chromeVisible = false;
    chrome.classList.add('is-hidden');
  }

  function showHint(duration = HINT_LIFETIME_MS) {
    hintUntil = performance.now() + duration;
    hint.classList.remove('is-hidden');
  }

  function handleLocal(id) {
    markActivity();
    switch (id) {
      case 'fullscreen':
        toggleFullscreen();
        break;
      case 'hint':
        showHint();
        break;
      case 'escape':
        if (machine.getState().quiet) dispatch('quiet', false);
        showChrome();
        break;
      case 'longpress':
        if (machine.getState().quiet) {
          dispatch('quiet', false);
          showChrome();
        }
        break;
      default:
        break;
    }
  }

  function toggleFullscreen() {
    const element = document.documentElement;
    if (document.fullscreenElement) {
      if (typeof document.exitFullscreen === 'function') document.exitFullscreen().catch(() => {});
      return;
    }
    if (!document.fullscreenEnabled || typeof element.requestFullscreen !== 'function') return;
    element.requestFullscreen().catch(() => {});
  }

  buttons.sound.addEventListener('click', () => {
    dispatch('mute', !machine.getState().muted);
    showChrome();
  });

  buttons.fullscreen.addEventListener('click', () => {
    handleLocal('fullscreen');
  });

  buttons.hint.addEventListener('click', () => {
    handleLocal('hint');
    showChrome();
  });

  buttons.quiet.addEventListener('click', () => {
    const next = !machine.getState().quiet;
    dispatch('quiet', next);
    if (next) hideChrome();
    else showChrome();
  });

  document.addEventListener('fullscreenchange', () => {
    buttons.fullscreen.setAttribute('aria-pressed', String(Boolean(document.fullscreenElement)));
  });

  function resize() {
    const viewportWidth = window.innerWidth;
    const viewportHeight = window.innerHeight;
    const width = Math.max(1, Math.min(viewportWidth, viewportHeight * (4 / 3)));
    const height = Math.round(width * (3 / 4));
    stage.style.width = `${Math.floor(width)}px`;
    stage.style.height = `${height}px`;
    const ratio = Math.min(window.devicePixelRatio || 1, 2);
    const canvasWidth = Math.max(1, Math.round(width * ratio));
    const canvasHeight = Math.max(1, Math.round(height * ratio));
    if (canvas.width !== canvasWidth) canvas.width = canvasWidth;
    if (canvas.height !== canvasHeight) canvas.height = canvasHeight;
    renderer.draw(true);
  }

  function updateAmbient(now) {
    const state = machine.getState();
    const ambientAllowed =
      state.mode === MODE.IDLE && state.angle === 0 && !reduced() && !paused;
    if (!ambientAllowed) return;
    if (
      !renderer.getProgram() &&
      now - lastActivity > IDLE_BREATH_DELAY_MS &&
      IDLE.length
    ) {
      startBreathing();
    }
    if (now >= nextBlinkAt && !renderer.getProgram() && BLINK.length) {
      nextBlinkAt = now + BLINK_MIN_MS + Math.random() * (BLINK_MAX_MS - BLINK_MIN_MS);
      renderer.playSequence(
        [
          { keys: BLINK, fps: BLINK_FPS },
          { keys: [...BLINK].reverse(), fps: BLINK_FPS },
        ],
        {
          onDone: () => {
            renderer.setResting(restingKeyFor(machine.getState()));
            startBreathing();
          },
        },
      );
    }
  }

  function updateChrome(now) {
    const state = machine.getState();
    if (state.quiet) {
      hideChrome();
      hint.classList.add('is-hidden');
      return;
    }
    if (now - lastActivity > CHROME_IDLE_MS) hideChrome();
    else showChrome();
    if (now > hintUntil) hint.classList.add('is-hidden');
  }

  function frame(now) {
    raf = window.requestAnimationFrame(frame);
    if (paused) return;
    renderer.advance(now);
    renderer.draw();
    updateAmbient(now);
    updateChrome(now);
  }

  function start() {
    if (raf) return;
    paused = false;
    raf = window.requestAnimationFrame(frame);
  }

  function pause() {
    paused = true;
    if (!raf) return;
    window.cancelAnimationFrame(raf);
    raf = 0;
  }

  /** Bring the picture back in step with the clock after a hidden spell. */
  function restoreClock() {
    const now = performance.now();
    if (needsRestage) {
      needsRestage = false;
      const state = machine.getState();
      lastIntent = intentOf(state);
      stageForState(state);
    } else if (hiddenAt) {
      renderer.shift(now - hiddenAt);
    }
    hiddenAt = 0;
    lastActivity = now;
  }

  document.addEventListener('visibilitychange', () => {
    if (document.hidden) {
      if (!paused) hiddenAt = performance.now();
      pause();
      return;
    }
    restoreClock();
    start();
  });

  window.addEventListener('pagehide', (event) => {
    if (!paused) hiddenAt = performance.now();
    pause();
    // A page kept in the back/forward cache keeps its input and its audio;
    // only the frame loop is stopped.
    if (event.persisted) return;
    sound.destroy();
    input.destroy();
    renderer.destroy();
    if (observer) observer.disconnect();
    window.removeEventListener('pointermove', markActivity);
    window.removeEventListener('pointerdown', markActivity);
  });

  window.addEventListener('pageshow', (event) => {
    if (!event.persisted || document.hidden) return;
    restoreClock();
    sound.resume();
    start();
  });

  // Any movement counts as presence: it brings the chrome back and keeps
  // the pet awake.
  window.addEventListener('pointermove', markActivity, { passive: true });
  window.addEventListener('pointerdown', markActivity, { passive: true });

  window.addEventListener('resize', resize);
  if (typeof ResizeObserver === 'function') {
    observer = new ResizeObserver(resize);
    observer.observe(root);
  }

  const api = {
    version: VERSION,
    command(action, value) {
      return dispatch(action, value);
    },
    getState() {
      const state = machine.getState();
      return {
        version: VERSION,
        mode: state.mode,
        angle: state.angle,
        quiet: state.quiet,
        muted: state.muted,
        sequence: state.sequence,
        program: renderer.getProgram() ? renderer.currentKey() : null,
        frame: renderer.currentKey(),
        ready: renderer.isReady(),
        reducedMotion: reduced(),
        actions: ACTION_NAMES,
      };
    },
  };
  window.Snowdrop = Object.freeze(api);

  resize();
  stageForState(machine.getState());
  lastIntent = intentOf(machine.getState());
  syncButtons(machine.getState());
  canvas.setAttribute('aria-label', describe(machine.getState()));
  renderer.load().then(() => {
    renderer.draw();
  });
  start();

  return api;
}

if (typeof document !== 'undefined') {
  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', () => boot());
  } else {
    boot();
  }
}
