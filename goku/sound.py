"""Teleport sound effects.

The sounds are synthesized from scratch (sine sweeps, filtered noise and a
metallic shimmer), so no audio files are shipped. You can also point the app
at your own WAV files with --sound-vanish / --sound-appear / --sound-poof.
"""

import os
import sys
import tempfile
import wave

import numpy as np

RATE = 44100


def _env(n, attack, decay):
    """Fast-attack exponential-decay envelope, times in seconds."""
    t = np.arange(n) / RATE
    a = np.clip(t / max(attack, 1e-4), 0, 1)
    return a * np.exp(-np.maximum(t - attack, 0) / decay)


def _sweep(duration, f0, f1, harmonics=(1.0, 0.35, 0.15)):
    """Exponential frequency sweep from f0 to f1 Hz."""
    n = int(duration * RATE)
    t = np.arange(n) / RATE
    freq = f0 * (f1 / f0) ** (t / duration)
    phase = 2 * np.pi * np.cumsum(freq) / RATE
    return sum(a * np.sin(phase * (i + 1)) for i, a in enumerate(harmonics))


def _whoosh(duration, rng, brightness=0.15):
    """Band-limited noise: white noise through two one-pole filters."""
    n = int(duration * RATE)
    noise = rng.standard_normal(n)
    lp = np.empty(n)
    acc = 0.0
    for i in range(n):  # tiny loop, runs once at startup
        acc += brightness * (noise[i] - acc)
        lp[i] = acc
    return lp - np.convolve(lp, np.ones(64) / 64, mode="same")  # remove rumble


def _place(buf, clip, start_s):
    i = int(start_s * RATE)
    end = min(len(buf), i + len(clip))
    buf[i:end] += clip[: end - i]


def synth_teleport(vanish=True, seed=7):
    """Return a mono float32 array in [-1, 1] for the vanish or appear sound."""
    rng = np.random.default_rng(seed)
    total = 0.75
    buf = np.zeros(int(total * RATE))

    # Timings match goku.effects with the default 0.5 s animation:
    # vanish squeezes you into the beam at ~0.15-0.33 s, flash at ~0.33 s;
    # appear flashes at ~0.17 s and expands you back by ~0.33 s.
    if vanish:
        # Low hum while the aura charges, then a rising "zhhwip" into the beam.
        hum = _sweep(0.18, 110, 180, (1.0, 0.5)) * _env(int(0.18 * RATE), 0.04, 0.12)
        _place(buf, 0.25 * hum, 0.0)
        zip_ = _sweep(0.16, 260, 2600) * _env(int(0.16 * RATE), 0.08, 0.05)
        _place(buf, 0.55 * zip_, 0.17)
        _place(buf, 1.6 * _whoosh(0.30, rng) * _env(int(0.30 * RATE), 0.08, 0.06), 0.15)
        ting_at = 0.32
    else:
        # Bright "ting" from the beam, then a falling "vwoomp" as you arrive.
        zip_ = _sweep(0.16, 2400, 240) * _env(int(0.16 * RATE), 0.005, 0.08)
        _place(buf, 0.55 * zip_, 0.16)
        _place(buf, 1.6 * _whoosh(0.30, rng) * _env(int(0.30 * RATE), 0.005, 0.07), 0.14)
        thump = _sweep(0.12, 140, 55, (1.0,)) * _env(int(0.12 * RATE), 0.003, 0.04)
        _place(buf, 0.6 * thump, 0.22)
        ting_at = 0.15

    # Metallic shimmer: a few inharmonic partials ringing out.
    n = int(0.4 * RATE)
    t = np.arange(n) / RATE
    ting = sum(a * np.sin(2 * np.pi * f * t) for f, a in ((3150, 1.0), (4730, 0.6), (6390, 0.35)))
    _place(buf, 0.18 * ting * _env(n, 0.002, 0.07), ting_at)

    peak = np.abs(buf).max()
    return (buf / peak * 0.85).astype(np.float32) if peak > 0 else buf.astype(np.float32)


def synth_poof(seed=11):
    """A soft "poof": a burst of breathy noise over a low thump.

    Two puffs a few milliseconds apart, one per clone, so it sounds fuller.
    """
    rng = np.random.default_rng(seed)
    buf = np.zeros(int(0.6 * RATE))
    for start, gain in ((0.0, 1.0), (0.045, 0.8)):
        breath = _whoosh(0.35, rng, brightness=0.08) * _env(int(0.35 * RATE), 0.004, 0.07)
        thump = _sweep(0.18, 120, 45, (1.0, 0.3)) * _env(int(0.18 * RATE), 0.002, 0.05)
        _place(buf, gain * 2.2 * breath, start)
        _place(buf, gain * 0.7 * thump, start)
    peak = np.abs(buf).max()
    return (buf / peak * 0.85).astype(np.float32)


def write_wav(path, samples):
    pcm = (np.clip(samples, -1, 1) * 32767).astype("<i2")
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(pcm.tobytes())


class SoundPlayer:
    """Plays the teleport sounds without blocking the video loop."""

    def __init__(self, enabled=True, vanish_path=None, appear_path=None, poof_path=None):
        self.enabled = enabled and sys.platform == "win32"
        self.paths = {}
        if not self.enabled:
            return
        cache = os.path.join(tempfile.gettempdir(), "goku-instant-transmission")
        os.makedirs(cache, exist_ok=True)
        synths = {
            "vanish": lambda: synth_teleport(vanish=True),
            "appear": lambda: synth_teleport(vanish=False),
            "poof": synth_poof,
        }
        custom = {"vanish": vanish_path, "appear": appear_path, "poof": poof_path}
        for key, make in synths.items():
            if custom[key]:
                self.paths[key] = custom[key]
            else:
                path = os.path.join(cache, f"{key}.wav")
                write_wav(path, make())
                self.paths[key] = path

    def _play(self, key):
        if not self.enabled:
            return
        import winsound

        winsound.PlaySound(
            self.paths[key],
            winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_NODEFAULT,
        )

    def play(self, vanish):
        """Teleport sound."""
        self._play("vanish" if vanish else "appear")

    def poof(self):
        """Clone smoke sound."""
        self._play("poof")
