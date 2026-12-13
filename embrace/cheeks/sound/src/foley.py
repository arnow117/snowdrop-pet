#!/usr/bin/env python3
"""Make the foley for the squirrel.

Eight short sounds are written as 48 kHz mono 16 bit PCM wav files into
``../assets`` next to this script.  Only numpy and the standard library are
used, so it runs anywhere Python does, from any working directory:

    python foley.py

The sounds are built the way the real things sound: a little breath in the
voice, a little grain in the fur, a floor with a bit of body in it, and
nothing that begins or ends with a click.
"""

from __future__ import annotations

import math
import os
import wave

import numpy as np

RATE = 48000
PEAK_DBFS = -4.0
SEED = 20261212

HERE = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.path.normpath(os.path.join(HERE, "..", "assets"))

VOICE_HARMONICS = (1.0, 0.44, 0.21, 0.1, 0.05, 0.025)


# --- small helpers --------------------------------------------------------


def seconds(duration: float) -> np.ndarray:
    """The time axis of a sound, in seconds."""
    return np.arange(int(round(duration * RATE)), dtype=np.float64) / RATE


def lowpass(x: np.ndarray, cutoff: float) -> np.ndarray:
    """A soft low pass, made from an exponential kernel."""
    tau = 1.0 / (2.0 * math.pi * max(20.0, cutoff))
    length = max(4, int(RATE * tau * 6.0))
    kernel = np.exp(-np.arange(length) / (RATE * tau))
    kernel /= kernel.sum()
    return np.convolve(x, kernel, mode="same")


def highpass(x: np.ndarray, cutoff: float) -> np.ndarray:
    return x - lowpass(x, cutoff)


def band(x: np.ndarray, low: float, high: float) -> np.ndarray:
    return lowpass(x, high) - lowpass(x, low)


def noise(length: int, rng: np.random.Generator) -> np.ndarray:
    return rng.normal(size=length)


def envelope(t: np.ndarray, attack: float, decay: float, hold: float = 0.0) -> np.ndarray:
    """A quick start, a hold, and a soft tail."""
    rise = 1.0 - np.exp(-t / max(1e-4, attack))
    fall = np.exp(-np.clip(t - hold, 0.0, None) / max(1e-4, decay))
    return rise * fall


def fade_edges(x: np.ndarray, attack: float = 0.0015, release: float = 0.018) -> np.ndarray:
    """A smooth start and a smooth end, so nothing clicks."""
    count = len(x)
    out = x.astype(np.float64).copy()
    head = min(count, max(2, int(RATE * attack)))
    tail = min(count, max(2, int(RATE * release)))
    if head > 1:
        ramp = 0.5 - 0.5 * np.cos(np.linspace(0.0, math.pi, head))
        out[:head] *= ramp
    if tail > 1:
        ramp = 0.5 + 0.5 * np.cos(np.linspace(0.0, math.pi, tail))
        out[-tail:] *= ramp
    return out


def normalise(x: np.ndarray, peak_dbfs: float = PEAK_DBFS) -> np.ndarray:
    """The loudest sample sits at the wanted level."""
    peak = float(np.max(np.abs(x))) if len(x) else 0.0
    if peak <= 1e-9:
        return x
    return x * (10.0 ** (peak_dbfs / 20.0) / peak)


def voiced(
    t: np.ndarray,
    f0: np.ndarray,
    rng: np.random.Generator,
    harmonics: tuple[float, ...] = VOICE_HARMONICS,
    wobble: float = 0.0,
) -> np.ndarray:
    """A small voice: a moving note with a few uneven harmonics."""
    if wobble > 0.0:
        f0 = f0 * (
            1.0
            + wobble * np.sin(2 * math.pi * 5.1 * t + 0.6)
            + wobble * 0.55 * np.sin(2 * math.pi * 11.7 * t + 2.1)
        )
    phase = 2 * math.pi * np.cumsum(f0) / RATE
    tone = np.zeros_like(phase)
    for index, amount in enumerate(harmonics):
        tone += amount * np.sin((index + 1) * phase + rng.uniform(0.0, 0.7))
    return tone


def write_wav(name: str, x: np.ndarray) -> str:
    """Write one sound and report where it went."""
    os.makedirs(ASSETS, exist_ok=True)
    data = np.clip(x, -1.0, 1.0)
    samples = (data * 32767.0).astype("<i2")
    path = os.path.join(ASSETS, name)
    with wave.open(path, "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(RATE)
        handle.writeframes(samples.tobytes())
    return path


# --- the sounds -----------------------------------------------------------


def touch(rng: np.random.Generator) -> np.ndarray:
    """A fingertip on the fur: a short, dry, soft brush."""
    t = seconds(0.11)
    count = len(t)

    # The fibre itself: a thin band of noise that grains as it moves.
    fibres = band(noise(count, rng), 900.0, 5200.0)
    grain = 1.0 + 0.45 * np.sin(2 * math.pi * 61.0 * t + 0.4)
    fibres = fibres * grain

    # The body of the touch: a little low thump under the brush.
    body = np.sin(2 * math.pi * 96.0 * t) * np.exp(-t / 0.020) * 0.35
    body += np.sin(2 * math.pi * 168.0 * t) * np.exp(-t / 0.013) * 0.18

    env = envelope(t, attack=0.0035, decay=0.030, hold=0.004)
    out = fibres * env * 0.9 + body
    out = lowpass(out, 7000.0)
    return fade_edges(out, attack=0.0012, release=0.016)


def ask(rng: np.random.Generator) -> np.ndarray:
    """A small curious chirp that goes up, and is not a machine."""
    t = seconds(0.23)

    # The note rises quickly, leans over, and falls away at the end.
    f0 = (
        430.0
        + 300.0 * (1.0 - np.exp(-t / 0.050))
        + 66.0 * np.sin(np.pi * np.clip(t / 0.13, 0.0, 1.0))
        - 270.0 * np.clip((t - 0.125) / 0.105, 0.0, 1.0) ** 2
    )
    tone = voiced(t, f0, rng, wobble=0.020)

    # Breath: the sound of air in a small throat.
    breath = band(noise(len(t), rng), 1500.0, 4600.0) * 0.085

    env = envelope(t, attack=0.010, decay=0.085, hold=0.085)
    out = tone * env + breath * np.clip(env * 1.4, 0.0, 1.0)

    # The first few milliseconds are a touch rougher, as a start is.
    out[: int(RATE * 0.012)] *= 1.0 + 0.25 * np.linspace(1.0, 0.0, int(RATE * 0.012))
    return fade_edges(out, attack=0.003, release=0.030)


def swish(rng: np.random.Generator) -> np.ndarray:
    """A ball of fur drawn quickly past the coat."""
    t = seconds(0.24)
    count = len(t)

    # The hiss of the fur, moving.
    hiss = band(noise(count, rng), 800.0, 3800.0)
    # The body of the movement, under the hiss.
    body = lowpass(noise(count, rng), 380.0)

    # The shape of the pass: in quickly, across, and out.
    shape = np.exp(-((t - 0.105) / 0.062) ** 2)
    shape = shape * (0.55 + 0.45 * np.sin(np.pi * np.clip(t / 0.24, 0, 1)))
    grain = 1.0 + 0.22 * np.sin(2 * math.pi * 87.0 * t)

    out = (hiss * 0.85 + body * 0.55) * shape * grain
    return fade_edges(out, attack=0.010, release=0.038)


def bounce(rng: np.random.Generator) -> np.ndarray:
    """A light hollow ball down onto a wooden floor."""
    t = seconds(0.18)

    # The slap: very short, and wooden.
    slap = band(noise(len(t), rng), 700.0, 3200.0) * np.exp(-t / 0.0035)

    # The ball itself: a few damped modes, each with its own length.
    modes = ((322.0, 0.085), (781.0, 0.052), (1460.0, 0.030), (2380.0, 0.017))
    ring = np.zeros_like(t)
    for frequency, decay in modes:
        ring += np.sin(2 * math.pi * frequency * t + rng.uniform(0, 1.0)) * np.exp(-t / decay)

    # The floor answering under it.
    floor = np.sin(2 * math.pi * 142.0 * t) * np.exp(-t / 0.035) * 0.5
    floor += np.sin(2 * math.pi * 74.0 * t) * np.exp(-t / 0.055) * 0.3

    out = slap * 0.75 + ring * 0.42 + floor
    return fade_edges(out, attack=0.0008, release=0.026)


def catch(rng: np.random.Generator) -> np.ndarray:
    """Two soft paws closing on the ball and holding it still."""
    t = seconds(0.15)

    def pat(at: float, strength: float) -> np.ndarray:
        local = t - at
        brushed = band(noise(len(t), rng), 180.0, 1100.0)
        pat_env = np.exp(-np.clip(local, 0.0, None) / 0.011) * (local > 0)
        soft = np.sin(2 * math.pi * 88.0 * local) * np.exp(-np.clip(local, 0, None) / 0.026) * (local > 0)
        return (brushed * 0.8 + soft * 0.55) * pat_env * strength

    out = pat(0.004, 1.0) + pat(0.040, 0.78)
    # The little squeeze of a paw settling.
    squeeze = (
        np.sin(2 * math.pi * 214.0 * (t - 0.055)) * np.exp(-np.clip(t - 0.055, 0, None) / 0.048) * 0.30
    )
    out = out + squeeze * (t > 0.055)
    return fade_edges(out, attack=0.0015, release=0.030)


def sniff(rng: np.random.Generator) -> np.ndarray:
    """Two small, careful breaths."""
    t = seconds(0.36)

    def inhale(at: float, length: float, strength: float, pitch: float) -> np.ndarray:
        local = t - at
        active = (local >= 0) & (local < length)
        shape = np.zeros_like(t)
        shape[active] = np.sin(np.pi * (local[active] / length) ** 0.72)
        air = band(noise(len(t), rng), 600.0, 3800.0)
        # The air gets brighter as the breath is drawn in.
        bright = band(noise(len(t), rng), 1400.0 + pitch * 900.0, 5200.0)
        body = np.sin(2 * math.pi * 305.0 * local) * np.exp(-np.clip(local, 0, None) / 0.05)
        return (air * 0.55 + bright * 0.45) * shape * strength + body * shape * 0.16

    out = inhale(0.010, 0.115, 1.0, 0.0) + inhale(0.185, 0.100, 0.86, 0.5)
    out = lowpass(out, 6000.0)
    return fade_edges(out, attack=0.004, release=0.035)


def happy(rng: np.random.Generator) -> np.ndarray:
    """A small, satisfied sound that ends low and soft."""
    t = seconds(0.32)

    # The note settles down as it goes.
    f0 = 392.0 - 88.0 * (1.0 - np.exp(-t / 0.11))
    tone = voiced(t, f0, rng, harmonics=(1.0, 0.34, 0.13, 0.05), wobble=0.012)

    breath = band(noise(len(t), rng), 1100.0, 3600.0) * 0.045
    env = envelope(t, attack=0.040, decay=0.115, hold=0.075)
    out = tone * env + breath * env

    # A little of the chest in it.
    out += np.sin(2 * math.pi * 126.0 * t) * env * 0.12
    return fade_edges(out, attack=0.010, release=0.055)


def rustle(rng: np.random.Generator) -> np.ndarray:
    """A ball rolling slowly over cloth."""
    t = seconds(0.42)
    count = len(t)

    bed = band(noise(count, rng), 260.0, 1900.0)
    # The cloth moves unevenly under a slow ball.
    uneven = (
        1.0
        + 0.35 * np.sin(2 * math.pi * 3.1 * t + 0.8)
        + 0.22 * np.sin(2 * math.pi * 7.4 * t + 2.3)
        + 0.14 * np.sin(2 * math.pi * 13.2 * t)
    )
    shape = np.sin(np.pi * np.clip(t / 0.42, 0, 1)) ** 0.8
    out = bed * uneven * shape * 0.9

    # The low part of the roll.
    out += lowpass(noise(count, rng), 220.0) * shape * 0.55

    # Two or three small catches of the seam as it turns.
    for at, strength in ((0.085, 0.5), (0.215, 0.34), (0.330, 0.22)):
        local = t - at
        tick = band(noise(count, rng), 1800.0, 4800.0) * np.exp(-np.clip(local, 0, None) / 0.006)
        out += tick * (local > 0) * strength

    return fade_edges(out, attack=0.020, release=0.060)


# --- the write ------------------------------------------------------------

SOUNDS = {
    "touch.wav": touch,
    "ask.wav": ask,
    "swish.wav": swish,
    "bounce.wav": bounce,
    "catch.wav": catch,
    "sniff.wav": sniff,
    "happy.wav": happy,
    "rustle.wav": rustle,
}


def main() -> None:
    os.makedirs(ASSETS, exist_ok=True)
    for index, (name, maker) in enumerate(SOUNDS.items()):
        rng = np.random.default_rng(SEED + index * 7919)
        signal = maker(rng)
        signal = normalise(fade_edges(signal))
        path = write_wav(name, signal)
        print(
            f"{name:<12} {len(signal) / RATE:6.3f}s  "
            f"peak {20 * math.log10(max(1e-9, float(np.max(np.abs(signal))))):6.2f} dBFS  "
            f"{os.path.getsize(path):>7d} bytes  {path}"
        )


if __name__ == "__main__":
    main()
