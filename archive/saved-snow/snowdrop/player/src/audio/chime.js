/**
 * Sound.
 *
 * The pet is silent until the user asks for sound. Everything is
 * synthesised with WebAudio, so the player ships no audio files and stays
 * a single offline document.
 *
 * The module only ever touches its own gain node. It never reads or
 * changes the device volume.
 */

/** Wind chime partials, a pentatonic set that sounds glassy. */
const CHIME_PARTIALS = [880, 1174.66, 1318.51, 1760, 2093];

/** Soft response to a touch, keyed by the hotspot that was hit. */
const TOUCH_TONES = {
  character: { frequency: 523.25, duration: 0.24, level: 0.5 },
  ball: { frequency: 659.25, duration: 0.3, level: 0.45 },
  bed: { frequency: 329.63, duration: 0.38, level: 0.4 },
  chime: { frequency: 987.77, duration: 0.22, level: 0.35 },
};

const MASTER_LEVEL = 0.16;

/**
 * Create the sound engine.
 *
 * @param {{ contextFactory?: () => AudioContext }} [options]
 */
export function createChime({ contextFactory } = {}) {
  let context = null;
  let master = null;
  let muted = true;
  let destroyed = false;
  const active = new Set();

  function createContext() {
    if (context) return context;
    const scope = typeof globalThis !== 'undefined' ? globalThis : {};
    const Ctor =
      contextFactory || scope.AudioContext || scope.webkitAudioContext || null;
    if (!Ctor) return null;
    try {
      context = new Ctor();
    } catch {
      context = null;
      return null;
    }
    master = context.createGain();
    master.gain.value = MASTER_LEVEL;
    master.connect(context.destination);
    return context;
  }

  function resumeContext() {
    if (!context) return false;
    if (context.state === 'suspended' && typeof context.resume === 'function') {
      context.resume().catch(() => {});
    }
    return context.state === 'running' || context.state === 'suspended';
  }

  function strike(frequency, startAt, duration, level) {
    if (!context || !master) return;
    const oscillator = context.createOscillator();
    const envelope = context.createGain();
    oscillator.type = 'sine';
    oscillator.frequency.setValueAtTime(frequency, startAt);
    envelope.gain.setValueAtTime(0.0001, startAt);
    envelope.gain.exponentialRampToValueAtTime(Math.max(level, 0.0002), startAt + 0.014);
    envelope.gain.exponentialRampToValueAtTime(0.0001, startAt + duration);
    oscillator.connect(envelope);
    envelope.connect(master);
    oscillator.start(startAt);
    oscillator.stop(startAt + duration + 0.05);
    active.add(oscillator);
    oscillator.onended = () => {
      active.delete(oscillator);
      try {
        oscillator.disconnect();
        envelope.disconnect();
      } catch {
        // The node is already gone, nothing to release.
      }
    };
  }

  function randomDetune(base) {
    const cents = (Math.random() - 0.5) * 18;
    return base * Math.pow(2, cents / 1200);
  }

  /** Ring the wind chime. */
  function chime() {
    if (muted || destroyed) return false;
    if (!createContext()) return false;
    resumeContext();
    const now = context.currentTime + 0.01;
    const count = 3 + Math.floor(Math.random() * 2);
    const order = CHIME_PARTIALS
      .slice()
      .sort(() => Math.random() - 0.5)
      .slice(0, count);
    order.forEach((frequency, index) => {
      const offset = index * (0.07 + Math.random() * 0.09);
      strike(
        randomDetune(frequency),
        now + offset,
        1.4 + Math.random() * 0.8,
        0.35 / Math.sqrt(order.length),
      );
    });
    return true;
  }

  /** A soft touch tone, used as the answer to a tap. */
  function touch(kind) {
    if (muted || destroyed) return false;
    const tone = TOUCH_TONES[kind];
    if (!tone) return false;
    if (!createContext()) return false;
    resumeContext();
    const now = context.currentTime + 0.01;
    strike(randomDetune(tone.frequency), now, tone.duration, tone.level);
    return true;
  }

  function setMuted(value) {
    const next = Boolean(value);
    if (next === muted) return;
    muted = next;
    if (muted) {
      releaseContext();
      return;
    }
    // Creating the context inside the click that switched sound on keeps
    // the browser from blocking playback.
    createContext();
    resumeContext();
  }

  function releaseContext() {
    for (const oscillator of active) {
      try {
        oscillator.stop();
      } catch {
        // Already stopped.
      }
    }
    active.clear();
    if (context) {
      try {
        if (master) master.disconnect();
        context.close();
      } catch {
        // The context is already closed.
      }
    }
    context = null;
    master = null;
  }

  /** Bring the sound back after the page was hidden or put in a cache. */
  function resume() {
    if (muted || destroyed) return false;
    if (!createContext()) return false;
    return resumeContext();
  }

  return {
    chime,
    touch,
    setMuted,
    resume,
    isMuted: () => muted,
    isDestroyed: () => destroyed,
    destroy() {
      destroyed = true;
      releaseContext();
    },
  };
}
