/**
 * Frame renderer.
 *
 * The player is a sequence player, not an animator: every pose on screen is
 * a real rendered frame. The renderer holds one program at a time, advances
 * it against a timestamp and paints the result onto the canvas.
 *
 * A program is a list of segments. Each segment is a list of explicit
 * frame keys, a frame rate and an optional hold after the segment ends.
 * That lets an action span the still frames and the motion frames at once,
 * for example the front view, then twelve greeting frames, then the
 * wishing pose.
 *
 * Nothing here scales, skews or crops a frame to fake motion. The only
 * transform is the uniform fit of the 4:3 frame onto the 4:3 canvas.
 */

/** Frames are decoded in small batches so the first frame lands quickly. */
const DECODE_BATCH = 8;

/** How long a reduced motion pose is held before the pet settles again. */
export const REDUCED_HOLD_MS = 4000;

function loadImage(url) {
  return new Promise((resolve) => {
    const image = new Image();
    image.decoding = 'async';
    image.onload = () => {
      if (typeof image.decode === 'function') {
        image.decode().then(() => resolve(image)).catch(() => resolve(image));
      } else {
        resolve(image);
      }
    };
    image.onerror = () => resolve(null);
    image.src = url;
  });
}

function chunk(items, size) {
  const batches = [];
  for (let index = 0; index < items.length; index += size) {
    batches.push(items.slice(index, index + size));
  }
  return batches;
}

/**
 * Create the renderer.
 *
 * @param {{
 *   canvas: HTMLCanvasElement,
 *   assets: object,
 *   reduced?: () => boolean,
 *   onError?: (message: string) => void,
 * }} options
 */
export function createRenderer({ canvas, assets, reduced = () => false, onError = () => {} }) {
  const context = canvas.getContext('2d', { alpha: true });
  const images = new Map();
  const failed = new Set();

  let restingKey = '12';
  let program = null;
  let ready = false;
  let lastDrawnKey = null;
  let lastWidth = 0;
  let lastHeight = 0;

  function keyForMotion(name, index) {
    return `${name}:${index}`;
  }

  function buildEntries() {
    const entries = [];
    const frames = assets.frames || {};
    const front = frames['12'];
    if (front) entries.push({ key: '12', url: front.url });
    if (assets.sleep) entries.push({ key: 'sleep', url: assets.sleep.url });
    if (assets.wish) entries.push({ key: 'wish', url: assets.wish.url });
    for (const [key, frame] of Object.entries(frames)) {
      if (key === '12') continue;
      entries.push({ key, url: frame.url });
    }
    for (const [name, motion] of Object.entries(assets.motions || {})) {
      motion.frames.forEach((frame, index) => {
        entries.push({ key: keyForMotion(name, index), url: frame.url });
      });
    }
    return entries;
  }

  async function load() {
    const entries = buildEntries();
    for (const batch of chunk(entries, DECODE_BATCH)) {
      const decoded = await Promise.all(batch.map((entry) => loadImage(entry.url)));
      batch.forEach((entry, index) => {
        const image = decoded[index];
        if (image) images.set(entry.key, image);
        else failed.add(entry.key);
      });
    }
    ready = true;
    if (failed.size) onError(`missing frames: ${[...failed].join(', ')}`);
    return { loaded: images.size, failed: [...failed] };
  }

  function imageFor(key) {
    const image = images.get(key);
    if (!image || !image.complete || !image.naturalWidth) return null;
    return image;
  }

  function setResting(key) {
    restingKey = key;
  }

  function currentSegment() {
    if (!program) return null;
    return program.segments[program.segment];
  }

  function currentKey() {
    if (!program) return restingKey;
    const segment = currentSegment();
    if (!segment || !segment.keys.length) return restingKey;
    return segment.keys[Math.min(program.index, segment.keys.length - 1)];
  }

  function stop() {
    program = null;
  }

  /**
   * Move the running program forward in time.
   *
   * Used when the page was hidden: the clock kept running, so the program
   * is shifted instead of being allowed to jump to its end.
   */
  function shift(deltaMs) {
    if (!program || !Number.isFinite(deltaMs)) return;
    program.segments.forEach((segment) => {
      segment.startedAt += deltaMs;
      if (Number.isFinite(segment.holdUntil)) segment.holdUntil += deltaMs;
    });
  }

  /**
   * Play a program.
   *
   * @param {Array<{keys: string[], fps?: number, holdMs?: number}>} segments
   * @param {{ loop?: 'once'|'pingpong', onDone?: () => void, onCycle?: () => void }} [options]
   * @returns {boolean} false when there is nothing to play
   */
  function playSequence(segments, options = {}) {
    if (!Array.isArray(segments) || !segments.length) return false;
    const usable = segments.filter((segment) => segment.keys && segment.keys.length);
    if (!usable.length) return false;

    const now = performance.now();
    const loop = options.loop || 'once';

    if (reduced() && loop !== 'pingpong') {
      // Reduced motion: arrive at the goal pose at once and hold it.
      const peak = options.reducedKey || usable[0].keys[usable[0].keys.length - 1];
      program = {
        segments: [
          {
            keys: [peak],
            fps: usable[0].fps || 12,
            holdMs: Math.max(usable[0].holdMs || 0, REDUCED_HOLD_MS),
            startedAt: now,
            holdUntil: now + Math.max(usable[0].holdMs || 0, REDUCED_HOLD_MS),
          },
        ],
        segment: 0,
        index: 0,
        loop: 'once',
        onDone: options.onDone,
        onCycle: options.onCycle,
        frozen: true,
        lastStep: 0,
      };
      return true;
    }

    program = {
      segments: usable.map((segment) => ({
        keys: segment.keys,
        fps: segment.fps || 12,
        holdMs: segment.holdMs || 0,
        startedAt: now,
        holdUntil: Infinity,
      })),
      segment: 0,
      index: 0,
      loop,
      onDone: options.onDone,
      onCycle: options.onCycle,
      frozen: false,
      lastStep: 0,
    };
    return true;
  }

  function advance(now) {
    if (!program) return;
    const segment = currentSegment();
    if (!segment) return;

    if (program.frozen) {
      if (now >= segment.holdUntil) {
        const onDone = program.onDone;
        program = null;
        if (onDone) onDone();
      }
      return;
    }

    if (program.loop === 'pingpong') {
      const span = segment.keys.length - 1;
      if (span <= 0) {
        program.index = 0;
        return;
      }
      const period = span * 2;
      const step = Math.floor(((now - segment.startedAt) / 1000) * segment.fps);
      const raw = Math.max(0, step) % period;
      program.index = raw <= span ? raw : period - raw;
      const cycle = Math.floor(Math.max(0, step) / period);
      if (cycle > program.lastStep) {
        program.lastStep = cycle;
        if (program.onCycle) program.onCycle();
      }
      return;
    }

    const step = Math.floor(((now - segment.startedAt) / 1000) * segment.fps);
    if (step >= segment.keys.length) {
      const holdUntil = segment.startedAt + (segment.keys.length * 1000) / segment.fps + segment.holdMs;
      if (segment.holdMs > 0 && now < holdUntil) {
        program.index = segment.keys.length - 1;
        return;
      }
      if (program.segment < program.segments.length - 1) {
        program.segment += 1;
        program.index = 0;
        program.segments[program.segment].startedAt = now;
        return;
      }
      const onDone = program.onDone;
      program = null;
      if (onDone) onDone();
      return;
    }
    program.index = Math.max(0, step);
  }

  /**
   * Paint the current frame.
   *
   * The canvas is only repainted when the frame or the canvas size
   * changed, so a resting pet costs nothing per frame.
   */
  function draw(force = false) {
    const key = currentKey();
    if (
      !force &&
      key === lastDrawnKey &&
      canvas.width === lastWidth &&
      canvas.height === lastHeight
    ) {
      return;
    }
    const image = imageFor(key);
    if (!image) return;
    if (!canvas.width || !canvas.height) return;
    context.clearRect(0, 0, canvas.width, canvas.height);
    context.imageSmoothingEnabled = true;
    context.imageSmoothingQuality = 'high';
    context.drawImage(image, 0, 0, canvas.width, canvas.height);
    lastDrawnKey = key;
    lastWidth = canvas.width;
    lastHeight = canvas.height;
  }

  return {
    load,
    draw,
    advance,
    setResting,
    stop,
    shift,
    playSequence,
    currentKey,
    currentProgress: () => ({
      key: currentKey(),
      segment: program ? program.segment : -1,
      index: program ? program.index : -1,
    }),
    isReady: () => ready,
    hasMotion: (name) => Boolean((assets.motions || {})[name]),
    hasKey: (key) => images.has(key),
    getProgram: () =>
      program
        ? {
            segment: program.segment,
            index: program.index,
            key: currentKey(),
            frozen: Boolean(program.frozen),
          }
        : null,
    destroy() {
      program = null;
      images.clear();
      failed.clear();
      ready = false;
    },
  };
}
