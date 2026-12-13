/**
 * The voice of the squirrel.
 *
 * A small closed world of its own: it watches the animal through
 * window.__snow.snapshot() and plays the eight foley sounds at the right
 * moments.  It never touches the scene, the interface or the size of
 * anything; the only thing it adds to the page is a small button in the
 * corner that only shows when it is wanted.
 *
 * The sounds are the ones foley.py made.  There is no music here.
 */

(() => {
  'use strict';

  const SOURCES = window.__snowVoices || {};
  const canvas = document.querySelector('#stage');
  if (!canvas) return;

  /** The floor, in the animal's own world units: the ball's radius. */
  const FLOOR_Z = 0.2101;
  /** Below this the ball is set down rather than dropped, and is silent. */
  const MIN_LANDING_SPEED = 0.25;
  /** Where the face is: the head barely moves, so this is a fixed place. */
  const FACE = { x: 0.5, y: 0.43, rx: 0.16, ry: 0.13 };

  const MASTER_LEVEL = 0.8;
  const LEVELS = {
    touch: 0.3,
    ask: 0.17,
    swish: 0.34,
    catch: 0.38,
    sniff: 0.24,
    happy: 0.19,
    rustle: 0.14,
  };
  const COOLDOWN = {
    touch: 0.45,
    ask: 1.1,
    swish: 0.24,
    bounce: 0.08,
    catch: 0.4,
    // The animal leans over the ball every seven to twelve seconds, so a
    // sniff is a rare thing rather than a constant one.  The first one
    // always sounds.
    sniff: 35,
    happy: 0.6,
    rustle: 1.1,
  };
  /** The light swish of a quick change of direction, and its own cooldown. */
  const REVERSE_COOLDOWN = 0.15;
  /** Below this a change of direction is only the first wobble of a drag. */
  const REVERSE_SPEED = 0.26;

  let context = null;
  let master = null;
  const buffers = new Map();
  const lastPlayed = new Map();
  const playing = new Set();
  let userMuted = false;
  let suspended = false;

  const clamp = (value, low, high) => (value < low ? low : value > high ? high : value);

  function isMuted() {
    return userMuted || suspended;
  }

  function decodeBase64(dataUrl) {
    const comma = dataUrl.indexOf(',');
    const binary = atob(dataUrl.slice(comma + 1));
    const bytes = new Uint8Array(binary.length);
    for (let index = 0; index < binary.length; index += 1) {
      bytes[index] = binary.charCodeAt(index);
    }
    return bytes;
  }

  /**
   * Read a wav file here and now.
   *
   * The sounds are parsed rather than decoded, so the very first touch can
   * already make a noise: nothing has to be waited for.
   */
  function parseWav(bytes) {
    try {
      const view = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);
      if (view.getUint32(0, false) !== 0x52494646) return null;
      if (view.getUint32(8, false) !== 0x57415645) return null;
      let offset = 12;
      let format = null;
      let data = null;
      while (offset + 8 <= bytes.length) {
        const id = view.getUint32(offset, false);
        const size = view.getUint32(offset + 4, true);
        const body = offset + 8;
        if (id === 0x666d7420) {
          format = {
            channels: view.getUint16(body + 2, true),
            sampleRate: view.getUint32(body + 4, true),
            bits: view.getUint16(body + 14, true),
          };
        } else if (id === 0x64617461) {
          data = { start: body, size };
        }
        offset = body + size + (size % 2);
      }
      if (!format || !data || format.bits !== 16) return null;
      const stride = format.channels * 2;
      const frames = Math.floor(data.size / stride);
      const samples = new Float32Array(frames * format.channels);
      for (let index = 0; index < samples.length; index += 1) {
        samples[index] = view.getInt16(data.start + index * 2, true) / 32768;
      }
      return { channels: format.channels, sampleRate: format.sampleRate, samples };
    } catch (error) {
      return null;
    }
  }

  function makeBuffer(parsed) {
    const buffer = context.createBuffer(
      parsed.channels,
      parsed.samples.length / parsed.channels,
      parsed.sampleRate,
    );
    for (let channel = 0; channel < parsed.channels; channel += 1) {
      const data = buffer.getChannelData(channel);
      for (let index = 0; index < data.length; index += 1) {
        data[index] = parsed.samples[index * parsed.channels + channel];
      }
    }
    return buffer;
  }

  /** Make the sound world, the first time the visitor touches the page. */
  function unlock() {
    if (!context) {
      const Ctor = window.AudioContext || window.webkitAudioContext;
      if (!Ctor) return;
      try {
        context = new Ctor();
      } catch (error) {
        context = null;
        return;
      }
      master = context.createGain();
      master.gain.value = MASTER_LEVEL;
      master.connect(context.destination);
      Object.keys(SOURCES).forEach(name => {
        const parsed = parseWav(decodeBase64(SOURCES[name]));
        if (!parsed) return;
        try {
          buffers.set(name, makeBuffer(parsed));
        } catch (error) {
          // A sound that cannot be read is simply not heard.
        }
      });
    }
    if (context.state === 'suspended') context.resume();
  }

  function allowed(name, seconds) {
    const now = performance.now() / 1000;
    const last = lastPlayed.get(name);
    if (last !== undefined && now - last < seconds) return false;
    lastPlayed.set(name, now);
    return true;
  }

  /** Stop everything that is sounding right now. */
  function cutSounds() {
    playing.forEach(source => {
      try {
        source.stop();
      } catch (error) {
        // It had already stopped.
      }
    });
    playing.clear();
  }

  /**
   * Play one sound, a little softly, and put it where the thing is.
   *
   * Nothing is spent on a cooldown unless the sound is really heard, so a
   * muted page does not swallow the first real touch when it is unmuted.
   */
  function play(name, options) {
    if (isMuted() || !context || !master) return false;
    const settings = options || {};
    const buffer = buffers.get(name);
    if (!buffer) return false;
    const cooldown =
      settings.cooldown === undefined ? COOLDOWN[name] : settings.cooldown;
    if (cooldown !== undefined && !allowed(name, cooldown)) return false;

    const source = context.createBufferSource();
    source.buffer = buffer;
    // Every sound is a little different each time, so nothing sounds like
    // a machine repeating itself.
    source.playbackRate.value = 0.965 + Math.random() * 0.07;
    const gain = context.createGain();
    gain.gain.value =
      settings.gain === undefined ? LEVELS[name] || 0.3 : clamp(settings.gain, 0, 1);
    source.connect(gain);
    if (context.createStereoPanner) {
      const panner = context.createStereoPanner();
      panner.pan.value = clamp(settings.pan || 0, -1, 1);
      gain.connect(panner);
      panner.connect(master);
    } else {
      gain.connect(master);
    }
    playing.add(source);
    source.onended = () => playing.delete(source);
    source.start(context.currentTime + (settings.delay || 0));
    return true;
  }

  // --- where the pointer is ------------------------------------------------

  function toFrame(event) {
    const rect = canvas.getBoundingClientRect();
    return {
      x: (event.clientX - rect.left) / Math.max(1, rect.width),
      y: (event.clientY - rect.top) / Math.max(1, rect.height),
    };
  }

  function onFace(point) {
    return (
      Math.abs(point.x - FACE.x) < FACE.rx && Math.abs(point.y - FACE.y) < FACE.ry
    );
  }

  // --- the pointer ---------------------------------------------------------

  let pending = null;
  let dragPointerId = null;
  let dragStartState = null;
  let dragStarted = false;
  let lastPoint = null;
  let lastMoveAt = 0;
  let lastDirection = null;

  /** Only the sound is set up here; the scene has not been touched yet. */
  function onPointerDownCapture(event) {
    unlock();
    const snapshot = readSnapshot();
    pending = {
      id: event.pointerId,
      state: snapshot ? snapshot.state : null,
      point: toFrame(event),
    };
  }

  /**
   * The scene's own handler runs first, so by now it has either taken the
   * ball or it has not.  Only a finger that really took the ball is
   * followed from here.
   */
  function onPointerDown(event) {
    if (!pending || pending.id !== event.pointerId) return;
    const snapshot = readSnapshot();
    const taken =
      pending.state !== 'drag' &&
      snapshot &&
      snapshot.state === 'drag' &&
      canvas.hasPointerCapture &&
      canvas.hasPointerCapture(event.pointerId);
    if (taken) {
      dragPointerId = event.pointerId;
      dragStartState = pending.state;
      dragStarted = false;
      // The reference is the ball itself, so the sound follows the ball and
      // not the finger.
      lastPoint = snapshot.ball;
      lastMoveAt = performance.now();
      lastDirection = null;
    } else if (pending.state !== 'drag' && onFace(pending.point)) {
      // A pat on the cheek: a small brush, and a chirp just after it.
      play('touch', {});
      play('ask', { delay: 0.09 });
    }
    pending = null;
  }

  function onPointerMove(event) {
    if (!dragStarted && dragPointerId === null) return;
    if (event.pointerId !== dragPointerId) return;
    // The scene's own handler runs first, so the ball has already moved by
    // the time this runs, and the sound follows the ball and not the
    // finger.  A ball that cannot move does not make a sound.
    const snapshot = readSnapshot();
    if (!snapshot || snapshot.state !== 'drag') return;
    const point = snapshot.ball;
    const now = performance.now();
    const step = Math.max(0.001, (now - lastMoveAt) / 1000);
    const dx = point.x - lastPoint.x;
    const dy = point.y - lastPoint.y;
    const distance = Math.hypot(dx, dy);
    if (distance > 0.004) {
      const speed = distance / step;
      const pan = clamp((point.x - 0.5) * 2, -1, 1);
      const direction = { x: dx / distance, y: dy / distance };
      if (!dragStarted) {
        // The first real movement: a brush past the coat, or a roll over
        // the cloth if the ball was lying on the floor.
        dragStarted = true;
        if (dragStartState === 'idle') play('rustle', { pan });
        else play('swish', { pan });
      } else if (lastDirection) {
        const dot = direction.x * lastDirection.x + direction.y * lastDirection.y;
        if (dot < -0.2 && speed > REVERSE_SPEED) {
          // It was dragged back the other way, and quickly.
          play('swish', { gain: LEVELS.swish * 0.55, pan, cooldown: REVERSE_COOLDOWN });
        } else if (speed < 0.35) {
          // Drawn slowly, the ball rolls over the cloth.
          play('rustle', { pan });
        }
      }
      // The direction is kept from the first movement, so a quick change of
      // direction is heard on the second one.
      lastDirection = direction;
      lastPoint = point;
      lastMoveAt = now;
    }
  }

  function onPointerUp(event) {
    // Only the finger that took the ball ends it; another finger coming
    // up does not change anything.
    if (event.pointerId !== dragPointerId) return;
    dragPointerId = null;
    dragStarted = false;
    lastDirection = null;
  }

  canvas.addEventListener('pointerdown', onPointerDownCapture, true);
  canvas.addEventListener('pointerdown', onPointerDown, false);
  // The scene's own handler was registered first, so by the time this runs
  // the ball has already moved.
  canvas.addEventListener('pointermove', onPointerMove, false);
  window.addEventListener('pointerup', onPointerUp, true);
  window.addEventListener('pointercancel', onPointerUp, true);

  // --- what the animal is doing -------------------------------------------

  function readSnapshot() {
    if (!window.__snow || typeof window.__snow.snapshot !== 'function') return null;
    try {
      return window.__snow.snapshot();
    } catch (error) {
      return null;
    }
  }

  function ballHeight() {
    if (!window.__snow || typeof window.__snow.ballPosition !== 'function') return null;
    try {
      const position = window.__snow.ballPosition();
      return position && position.length > 2 ? position[2] : null;
    } catch (error) {
      return null;
    }
  }

  let previous = null;
  let lastHeight = null;
  let lastHeightAt = 0;
  let lastSpeed = 0;
  let hop = 0;

  /**
   * The ball landing, worked out from its real height above the floor.
   *
   * The floor holds the ball still, so the step that lands is shorter than
   * the fall before it.  The sound is therefore taken from the greater of
   * the two speeds, and the first touch of a drop is louder than the small
   * hop that follows it.
   */
  function checkLanding(now, snapshot) {
    const height = ballHeight();
    if (height === null) return;
    const time = now / 1000;
    if (lastHeight === null) {
      lastHeight = height;
      lastHeightAt = time;
      return;
    }
    const step = Math.max(1 / 240, time - lastHeightAt);
    const speed = (lastHeight - height) / step;
    const was = lastHeight;
    lastHeight = height;
    lastHeightAt = time;
    const approach = Math.max(lastSpeed, speed);
    lastSpeed = speed;

    // The ball is only heard landing if it was on its way down: either the
    // frame before this one or this one is a fall.  A ball that is being
    // held against the floor by a finger is silent.
    const falling = (previous && previous.state === 'fall') ||
      (snapshot && snapshot.state === 'fall');
    if (!falling) return;
    if (snapshot && snapshot.state === 'drag') return;
    if (was <= FLOOR_Z + 0.0001 || height > FLOOR_Z + 0.0001) return;
    if (approach < MIN_LANDING_SPEED) return;

    const pan = snapshot ? clamp((snapshot.ball.x - 0.5) * 2.1, -1, 1) : 0;
    const level = clamp(0.12 + approach * 0.26, 0.1, 0.55) * (hop === 0 ? 1 : 0.55);
    hop += 1;
    play('bounce', { gain: level, pan });
  }

  function react(now, before) {
    const state = now.state;
    const was = before ? before.state : state;

    if (state !== was) {
      if (was === 'reach' && state === 'lift') {
        // The paws close on the ball.
        play('catch', { gain: LEVELS.catch });
      }
      if (was === 'lift' && state === 'hold') {
        // The ball is settled and held.
        play('happy', { gain: LEVELS.happy });
      }
      if (state === 'fall' && was !== 'fall') {
        // A new fall: the old speed is of no use, and this is the first
        // touch of this drop.
        lastSpeed = 0;
        hop = 0;
      }
    }

    // A natural lean over the ball, while it is held, is worth a sniff.
    if (
      state === 'hold' &&
      now.tilt > 0.14 &&
      (!before || before.tilt <= 0.14)
    ) {
      play('sniff', { gain: LEVELS.sniff });
    }
  }

  function watch(now) {
    const snapshot = readSnapshot();
    if (snapshot) {
      react(snapshot, previous);
      checkLanding(now, snapshot);
    }
    previous = snapshot;
    window.requestAnimationFrame(watch);
  }
  window.requestAnimationFrame(watch);

  // --- the sound on and off ------------------------------------------------

  const button = document.createElement('button');
  button.type = 'button';
  button.textContent = '声';
  button.title = '声音 (M)';
  button.setAttribute('aria-label', '声音开关');
  button.style.cssText = [
    'position:fixed',
    'right:12px',
    'bottom:12px',
    'width:30px',
    'height:30px',
    'padding:0',
    'border:0',
    'border-radius:50%',
    'background:rgba(40,34,28,0.28)',
    'color:#f6f1e8',
    'font:12px/1 system-ui,sans-serif',
    'cursor:pointer',
    'opacity:0',
    'transition:opacity .18s ease',
    'pointer-events:auto',
    'z-index:10',
  ].join(';');

  function showButton() {
    button.style.opacity = '1';
  }

  function hideButton() {
    if (document.activeElement !== button) button.style.opacity = '0';
  }

  function paintButton() {
    button.textContent = isMuted() ? '静' : '声';
  }

  button.addEventListener('mouseenter', showButton);
  button.addEventListener('mouseleave', hideButton);
  button.addEventListener('focus', showButton);
  button.addEventListener('blur', hideButton);
  button.addEventListener('click', () => {
    // The click is on the button, not on the canvas, so the animal is not
    // touched by it.
    toggleMute();
  });

  document.body.appendChild(button);
  paintButton();

  function toggleMute() {
    userMuted = !userMuted;
    if (userMuted) {
      cutSounds();
    } else if (!suspended) {
      // The sound world comes back with the sound.
      unlock();
    }
    paintButton();
  }

  window.addEventListener('keydown', event => {
    if (event.repeat || event.altKey || event.ctrlKey || event.metaKey) return;
    if (event.code !== 'KeyM') return;
    toggleMute();
    event.preventDefault();
  });

  // A page that is not being looked at is a page that should be quiet.
  function suspendPage() {
    suspended = true;
    cutSounds();
    previous = null;
    lastHeight = null;
    lastSpeed = 0;
    if (context && context.state === 'running') context.suspend();
    paintButton();
  }

  /**
   * The page is back.  The sound world is not made here: it is only made
   * by a hand on the canvas, or by the sound button, because a browser
   * will not let a page make a noise before anyone has touched it.
   */
  function resumePage() {
    suspended = document.hidden;
    previous = null;
    lastHeight = null;
    lastSpeed = 0;
    if (!suspended && !userMuted && context && context.state === 'suspended') {
      context.resume();
    }
    paintButton();
  }

  document.addEventListener('visibilitychange', () => {
    if (document.hidden) suspendPage();
    else resumePage();
  });
  window.addEventListener('pageshow', resumePage);
  window.addEventListener('pagehide', suspendPage);
})();
