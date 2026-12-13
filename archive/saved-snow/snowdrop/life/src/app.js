(() => {
  'use strict';

  const assets = JSON.parse(document.getElementById('assets').textContent);
  const stage = document.getElementById('stage');
  const videos = [document.getElementById('a'), document.getElementById('b')];
  const sleepFrame = document.getElementById('sleep-frame');
  const controls = document.getElementById('controls');
  const hint = document.getElementById('hint');
  const notice = document.getElementById('notice');
  const soundButton = document.getElementById('sound');
  const quietButton = document.getElementById('quiet');
  const pulse = document.getElementById('pulse');
  const reduced = window.matchMedia('(prefers-reduced-motion: reduce)');
  stage.style.backgroundImage = `url("${assets.poster}")`;
  if (assets.nap) sleepFrame.src = assets.nap;

  let active = -1;
  let mode = 'idle';
  let quiet = false;
  let muted = true;
  let suspended = document.hidden;
  let generation = 0;
  let starting = null;
  let queued = null;
  let idleTimer = 0;
  let spontaneousTimer = 0;
  let chromeTimer = 0;
  let noticeTimer = 0;
  let gesture = null;
  let holdTimer = 0;
  let audio = null;
  let resting = false;

  function message(text, permanent = false) {
    clearTimeout(noticeTimer);
    notice.textContent = text;
    if (!permanent) noticeTimer = setTimeout(() => { notice.textContent = ''; }, 2400);
  }

  function setChrome() {
    clearTimeout(chromeTimer);
    controls.classList.toggle('hidden', quiet);
    if (!quiet) chromeTimer = setTimeout(() => controls.classList.add('hidden'), 6000);
  }

  function activity() {
    if (!quiet) setChrome();
  }

  function setQuiet(value) {
    quiet = value;
    quietButton.setAttribute('aria-pressed', String(quiet));
    quietButton.setAttribute('aria-label', quiet ? '退出纯净模式' : '进入纯净模式');
    if (quiet) hint.classList.add('hidden');
    setChrome();
  }

  function setMuted(value) {
    muted = value;
    soundButton.setAttribute('aria-pressed', String(!muted));
    soundButton.setAttribute('aria-label', muted ? '打开声音' : '关闭声音');
    soundButton.textContent = muted ? '♪' : '♫';
    if (!muted) {
      const Audio = window.AudioContext || window.webkitAudioContext;
      if (Audio && !audio) audio = new Audio();
      if (audio && audio.state === 'suspended') audio.resume().catch(() => {});
    }
  }

  function chime() {
    if (muted || !audio) return;
    if (audio.state === 'suspended') audio.resume().catch(() => {});
    [880, 1174.66, 1318.51].forEach((frequency, index) => {
      const oscillator = audio.createOscillator();
      const gain = audio.createGain();
      const start = audio.currentTime + index * 0.1;
      oscillator.type = 'sine';
      oscillator.frequency.setValueAtTime(frequency, start);
      gain.gain.setValueAtTime(0.0001, start);
      gain.gain.exponentialRampToValueAtTime(0.035, start + 0.02);
      gain.gain.exponentialRampToValueAtTime(0.0001, start + 1.5);
      oscillator.connect(gain);
      gain.connect(audio.destination);
      oscillator.onended = () => { oscillator.disconnect(); gain.disconnect(); };
      oscillator.start(start);
      oscillator.stop(start + 1.55);
    });
  }

  function clearAmbient() {
    clearTimeout(idleTimer);
    clearTimeout(spontaneousTimer);
    idleTimer = 0;
    spontaneousTimer = 0;
  }

  function idleLater() {
    if (suspended || mode !== 'idle' || reduced.matches) return;
    resting = true;
    clearTimeout(idleTimer);
    idleTimer = setTimeout(() => {
      idleTimer = 0;
      if (mode === 'idle' && !suspended && !reduced.matches) playClip('idle');
    }, 4000 + Math.random() * 7000);
  }

  function spontaneousLater() {
    clearTimeout(spontaneousTimer);
    if (suspended || mode !== 'idle' || reduced.matches) return;
    spontaneousTimer = setTimeout(() => {
      if (mode !== 'idle' || suspended || reduced.matches) return;
      mode = 'attention';
      playClip('attention');
    }, 45000 + Math.random() * 45000);
  }

  function watchSegment(video, token, name) {
    if (name !== 'idle' && name !== 'falling') return;
    const limit = name === 'idle' ? Math.min(5.86, video.duration - 0.04) : 2.99;
    const tick = () => {
      if (token !== generation || suspended || videos[active] !== video) return;
      if (video.currentTime >= limit || video.ended) {
        video.pause();
        if (name === 'falling' && mode === 'sleep') {
          sleepFrame.classList.add('active');
          resting = true;
        } else if (name === 'idle' && mode === 'idle') {
          idleLater();
        }
        return;
      }
      if (typeof video.requestVideoFrameCallback === 'function') video.requestVideoFrameCallback(tick);
      else requestAnimationFrame(tick);
    };
    if (typeof video.requestVideoFrameCallback === 'function') video.requestVideoFrameCallback(tick);
    else requestAnimationFrame(tick);
  }

  function waitFor(video, event) {
    return new Promise((resolve, reject) => {
      const done = () => { cleanup(); resolve(); };
      const failed = () => { cleanup(); reject(new Error('decode')); };
      const cleanup = () => { video.removeEventListener(event, done); video.removeEventListener('error', failed); };
      video.addEventListener(event, done, { once: true });
      video.addEventListener('error', failed, { once: true });
    });
  }

  async function playClip(name) {
    clearTimeout(idleTimer);
    idleTimer = 0;
    if (name !== 'idle') clearTimeout(spontaneousTimer);
    resting = false;
    if (suspended) {
      queued = name;
      return;
    }
    const token = ++generation;
    const index = active === 0 ? 1 : 0;
    const video = videos[index];
    const source = ['idle', 'falling', 'waking'].includes(name) ? 'attention' : name;
    starting = { name, index, token };
    video.dataset.token = String(token);
    video.pause();
    try {
      if (video.dataset.source !== source) {
        video.src = assets.clips[source];
        video.dataset.source = source;
        video.load();
      }
      if (video.readyState < 1) await waitFor(video, 'loadedmetadata');
      if (token !== generation || suspended) return;
      let from = name === 'idle' ? 4.35 : name === 'falling' ? 0.8 : name === 'waking' ? 3 : 0;
      if (from >= video.duration) from = 0;
      if (Math.abs(video.currentTime - from) > 0.01) {
        const seeked = waitFor(video, 'seeked');
        video.currentTime = from;
        await seeked;
      }
      if (token !== generation || suspended) return;
      video.playbackRate = name === 'falling' ? 0.85 : 1;
      await video.play();
      if (token !== generation || suspended) {
        if (video.dataset.token === String(token)) video.pause();
        return;
      }
      const previous = active;
      active = index;
      starting = null;
      video.dataset.clip = name;
      video.classList.add('active');
      sleepFrame.classList.remove('active');
      if (previous >= 0) {
        videos[previous].pause();
        videos[previous].classList.remove('active');
      }
      notice.textContent = '';
      watchSegment(video, token, name);
    } catch (error) {
      if (token !== generation || suspended) return;
      starting = null;
      mode = 'idle';
      if (error.name === 'NotAllowedError') message('轻触画面开始播放', true);
      else message('视频无法播放：设备可能不支持此编码。', true);
    }
  }

  function returnToIdle() {
    mode = 'idle';
    if (!reduced.matches) {
      playClip('idle');
      spontaneousLater();
    }
  }

  videos.forEach((video, index) => {
    video.addEventListener('ended', () => {
      if (active !== index || suspended) return;
      if (mode === 'sleep') {
        sleepFrame.classList.add('active');
        resting = true;
      } else if (video.dataset.clip === 'idle') idleLater();
      else returnToIdle();
    });
    video.addEventListener('error', () => {
      if (active === index) message('视频无法播放：设备可能不支持此编码。', true);
    });
  });

  function wake() {
    if (mode !== 'sleep') return;
    if ((starting && starting.name === 'falling') || queued === 'falling') {
      generation += 1;
      if (starting) videos[starting.index].pause();
      starting = null;
      queued = null;
      returnToIdle();
      return;
    }
    mode = 'wake';
    // A touch during the approach resumes from the current video position.
    if (active >= 0 && videos[active].dataset.clip === 'falling' && !resting && !starting && !suspended) {
      const video = videos[active];
      video.playbackRate = 1;
      video.dataset.clip = 'waking';
      generation += 1;
      video.play().catch(() => message('轻触画面继续播放', true));
    } else {
      playClip('waking');
    }
  }

  function command(action, value) {
    if (typeof action !== 'string') return false;
    if (action === 'mute' || action === 'quiet') {
      if (typeof value !== 'boolean') return false;
      if (action === 'mute') setMuted(value);
      else setQuiet(value);
      return true;
    }
    if (value !== undefined && value !== null) return false;
    if (action === 'chime') {
      chime();
      if (mode === 'sleep') wake();
      else { mode = 'attention'; playClip('attention'); }
      return true;
    }
    if (action === 'wake') { wake(); return true; }
    if (action === 'sleep') {
      if (!assets.nap) { message('小憩画面暂未提供'); return false; }
      mode = 'sleep';
      playClip('falling');
      return true;
    }
    if (!['attention', 'greet', 'play'].includes(action) || !assets.clips[action]) {
      if (['greet', 'play'].includes(action)) message('这个动作暂未提供');
      return false;
    }
    if (mode === 'sleep') { wake(); return true; }
    mode = action;
    playClip(action);
    return true;
  }

  function feedback(x, y) {
    pulse.style.left = `${x - 16}px`;
    pulse.style.top = `${y - 16}px`;
    pulse.classList.remove('show');
    void pulse.offsetWidth;
    pulse.classList.add('show');
  }

  function target(x, y) {
    let ballX = 0.5;
    let ballY = 0.69;
    let ballRadiusY = 0.13;
    const video = active < 0 ? null : videos[active];
    const clip = video ? video.dataset.clip : '';
    const time = video ? video.currentTime : 0;
    if (mode === 'sleep' && resting) {
      ballX = 0.6;
      ballY = 0.72;
    } else if (clip === 'greet' && time >= 1.3 && time <= 4.2) {
      ballX = 0.505;
      ballY = 0.875;
    } else if (video && video.dataset.source === 'attention' && time >= 1.5 && time <= 3.25) {
      ballX = 0.6;
      ballY = 0.72;
    } else if (clip === 'play') {
      ballRadiusY = 0.23;
    }
    if (((x - ballX) / 0.13) ** 2 + ((y - ballY) / ballRadiusY) ** 2 <= 1) return 'play';
    if (((x - 0.79) / 0.105) ** 2 + ((y - 0.21) / 0.16) ** 2 <= 1) return 'chime';
    if (((x - 0.16) / 0.16) ** 2 + ((y - 0.76) / 0.14) ** 2 <= 1) return 'sleep';
    if (((x - 0.33) / 0.095) ** 2 + ((y - 0.35) / 0.1) ** 2 <= 1 ||
        ((x - 0.67) / 0.095) ** 2 + ((y - 0.35) / 0.1) ** 2 <= 1) return 'attention';
    if (((x - 0.5) / 0.25) ** 2 + ((y - 0.5) / 0.2) ** 2 <= 1 ||
        ((x - 0.5) / 0.25) ** 2 + ((y - 0.78) / 0.17) ** 2 <= 1) return 'greet';
    return null;
  }

  stage.addEventListener('pointerdown', (event) => {
    if (!event.isPrimary || event.target.closest('button')) return;
    activity();
    gesture = { id: event.pointerId, x: event.clientX, y: event.clientY, moved: false, held: false };
    clearTimeout(holdTimer);
    holdTimer = setTimeout(() => {
      if (gesture && !gesture.moved) { gesture.held = true; setQuiet(!quiet); }
    }, 650);
    try { stage.setPointerCapture(event.pointerId); } catch (_) {}
  });
  stage.addEventListener('pointermove', (event) => {
    if (gesture && gesture.id === event.pointerId && Math.hypot(event.clientX - gesture.x, event.clientY - gesture.y) > 10) {
      gesture.moved = true;
      clearTimeout(holdTimer);
    }
  });
  stage.addEventListener('pointerup', (event) => {
    if (!gesture || gesture.id !== event.pointerId) return;
    const current = gesture;
    hint.classList.add('hidden');
    gesture = null;
    clearTimeout(holdTimer);
    if (current.moved || current.held) return;
    const rect = stage.getBoundingClientRect();
    const x = event.clientX - rect.left;
    const y = event.clientY - rect.top;
    const action = target(x / rect.width, y / rect.height);
    feedback(x, y);
    if (mode === 'sleep' && ['attention', 'greet', 'play', 'sleep'].includes(action)) command('wake');
    else if (action) command(action);
    else if (active < 0 && !starting) playClip('attention');
  });
  function cancelGesture() { gesture = null; clearTimeout(holdTimer); }
  stage.addEventListener('pointercancel', cancelGesture);
  stage.addEventListener('lostpointercapture', cancelGesture);
  window.addEventListener('blur', cancelGesture);
  window.addEventListener('pointermove', activity, { passive: true });
  soundButton.addEventListener('click', () => { command('mute', !muted); activity(); });
  quietButton.addEventListener('click', () => command('quiet', !quiet));
  window.addEventListener('keydown', (event) => {
    if (event.altKey || event.ctrlKey || event.metaKey || /^(INPUT|TEXTAREA|SELECT)$/.test(event.target.tagName)) return;
    const key = event.key.toLowerCase();
    const action = { g: 'greet', p: 'play', s: 'sleep', w: 'wake', c: 'chime', a: 'attention' }[key];
    if (action) command(action);
    else if (key === 'm') command('mute', !muted);
    else if (key === 'q') command('quiet', !quiet);
    else if (key === 'escape') command('quiet', false);
    else return;
    event.preventDefault();
    activity();
  });

  function suspend() {
    if (suspended) return;
    suspended = true;
    cancelGesture();
    clearAmbient();
    if (starting) {
      queued = starting.name;
      videos[starting.index].pause();
      starting = null;
      generation += 1;
    }
    if (active >= 0) videos[active].pause();
  }
  function resume() {
    if (!suspended || document.hidden) return;
    suspended = false;
    if (queued) {
      const next = queued;
      queued = null;
      playClip(next);
    } else if (active >= 0 && !resting && !videos[active].ended) {
      videos[active].play().then(() => watchSegment(videos[active], generation, videos[active].dataset.clip))
        .catch(() => message('轻触画面继续播放', true));
    } else if (mode === 'idle') idleLater();
    if (mode === 'idle') spontaneousLater();
  }
  document.addEventListener('visibilitychange', () => document.hidden ? suspend() : resume());
  window.addEventListener('pagehide', suspend);
  window.addEventListener('pageshow', (event) => { if (event.persisted) resume(); });

  window.Snowdrop = Object.freeze({
    command,
    getState: () => ({ mode, quiet, muted, clip: active < 0 ? null : videos[active].dataset.clip, pending: starting ? starting.name : queued, available: [...Object.keys(assets.clips), ...(assets.nap ? ['sleep'] : [])], paused: suspended, resting }),
  });
  setMuted(true);
  setQuiet(false);
  setTimeout(() => hint.classList.add('hidden'), 8000);
  if (!reduced.matches) playClip('attention');
})();
