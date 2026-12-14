"""Audio: Sprecher (Kokoro, Open Source), synthetische SFX und Musik, Mix.

Alles lokal, keine API, keine Kosten. Samplerate intern 24 kHz (Kokoro-Ausgabe).
"""
from __future__ import annotations

import math
from functools import lru_cache
from pathlib import Path

import numpy as np

SR = 24000
_RNG = np.random.default_rng(7)


# --------------------------------------------------------------------------- TTS
class Voice:
    """Wrapper um Kokoro-ONNX (Apache-2.0). Modell liegt in pipeline/models/."""

    def __init__(self, model_dir: Path, voice: str = "am_michael", lang: str = "en-us"):
        from kokoro_onnx import Kokoro

        self.k = Kokoro(str(model_dir / "kokoro-v1.0.onnx"), str(model_dir / "voices-v1.0.bin"))
        self.voice = voice
        self.lang = lang

    def say(self, text: str, speed: float = 1.0) -> np.ndarray:
        samples, sr = self.k.create(text, voice=self.voice, speed=speed, lang=self.lang)
        assert sr == SR, sr
        return trim_silence(samples.astype(np.float32))


def trim_silence(x: np.ndarray, thr: float = 0.01) -> np.ndarray:
    idx = np.where(np.abs(x) > thr)[0]
    if len(idx) == 0:
        return x
    a = max(0, idx[0] - int(0.02 * SR))
    b = min(len(x), idx[-1] + int(0.06 * SR))
    return x[a:b]


# --------------------------------------------------------------------------- Helfer
def _t(dur: float) -> np.ndarray:
    return np.arange(int(dur * SR)) / SR


def _env(n: int, attack: float = 0.005, decay: float = 0.2) -> np.ndarray:
    t = np.arange(n) / SR
    a = np.clip(t / max(attack, 1e-4), 0, 1)
    return a * np.exp(-t / max(decay, 1e-4))


def _lowpass(x: np.ndarray, cutoff: float) -> np.ndarray:
    a = math.exp(-2 * math.pi * cutoff / SR)
    y = np.empty_like(x)
    acc = 0.0
    for i, v in enumerate(x):
        acc = (1 - a) * v + a * acc
        y[i] = acc
    return y


def _bandsweep(n: int, f0: float, f1: float) -> np.ndarray:
    """Rauschen durch wandernden Bandpass (für Whoosh)."""
    noise = _RNG.standard_normal(n).astype(np.float32)
    out = np.zeros(n, np.float32)
    lp1 = lp2 = 0.0
    freqs = np.geomspace(f0, f1, n)
    for i in range(n):
        a = math.exp(-2 * math.pi * freqs[i] / SR)
        lp1 = (1 - a) * noise[i] + a * lp1
        a2 = math.exp(-2 * math.pi * freqs[i] * 0.5 / SR)
        lp2 = (1 - a2) * noise[i] + a2 * lp2
        out[i] = lp1 - lp2
    return out


def _norm(x: np.ndarray, peak: float = 0.9) -> np.ndarray:
    m = np.max(np.abs(x)) or 1.0
    return (x / m * peak).astype(np.float32)


# --------------------------------------------------------------------------- SFX
@lru_cache(maxsize=None)
def sfx(name: str) -> np.ndarray:
    n = lambda d: int(d * SR)  # noqa: E731
    if name == "whoosh":
        d = 0.32
        x = _bandsweep(n(d), 300, 3500)
        w = np.sin(np.linspace(0, math.pi, n(d))) ** 2
        return _norm(x * w, 0.5)
    if name == "pop":
        t = _t(0.09)
        f = 900 * np.exp(-t * 40) + 250
        return _norm(np.sin(2 * math.pi * np.cumsum(f) / SR) * _env(len(t), 0.001, 0.03), 0.7)
    if name == "thud":
        t = _t(0.45)
        f = 90 * np.exp(-t * 6) + 40
        body = np.sin(2 * math.pi * np.cumsum(f) / SR) * _env(len(t), 0.001, 0.12)
        click = _RNG.standard_normal(len(t)) * _env(len(t), 0.0005, 0.01) * 0.6
        return _norm(body + click, 0.95)
    if name == "ding":
        t = _t(0.9)
        x = sum(np.sin(2 * math.pi * 1568 * k * t) / k ** 1.5 for k in (1, 2.01, 3.02))
        return _norm(x * _env(len(t), 0.001, 0.25), 0.5)
    if name == "cash":
        a = sfx("ding")
        b = np.concatenate([np.zeros(n(0.09)), a])[: len(a) + n(0.09)]
        a = np.concatenate([a, np.zeros(n(0.09))])
        return _norm(a + b * 0.8, 0.5)
    if name == "zap":
        t = _t(0.4)
        f = 220 + 160 * np.sin(2 * math.pi * 18 * t)
        x = np.sign(np.sin(2 * math.pi * np.cumsum(f) / SR))
        return _norm(x * _env(len(t), 0.001, 0.15), 0.35)
    if name == "chomp":
        out = np.zeros(n(0.35), np.float32)
        for st in (0.0, 0.16):
            b = _lowpass(_RNG.standard_normal(n(0.08)).astype(np.float32), 1800)
            b *= _env(len(b), 0.002, 0.025)
            out[n(st): n(st) + len(b)] += b
        return _norm(out, 0.6)
    if name == "gulp":
        t = _t(0.22)
        f = 500 * np.exp(-t * 9) + 120
        return _norm(np.sin(2 * math.pi * np.cumsum(f) / SR) * np.sin(np.linspace(0, math.pi, len(t))), 0.55)
    if name == "cough":
        out = np.zeros(n(0.7), np.float32)
        for st in (0.0, 0.22, 0.42):
            b = _lowpass(_RNG.standard_normal(n(0.14)).astype(np.float32), 1200)
            b *= _env(len(b), 0.004, 0.05)
            out[n(st): n(st) + len(b)] += b
        return _norm(out, 0.6)
    if name == "boing":
        t = _t(0.5)
        f = 180 + 120 * t / 0.5 + 25 * np.sin(2 * math.pi * 14 * t)
        return _norm(np.sin(2 * math.pi * np.cumsum(f) / SR) * _env(len(t), 0.002, 0.25), 0.5)
    if name == "fall":
        t = _t(0.6)
        f = 1400 * np.exp(-t * 3.5) + 200
        return _norm(np.sin(2 * math.pi * np.cumsum(f) / SR) * np.clip(1 - t / 0.6, 0, 1), 0.35)
    if name == "sting":
        t = _t(1.1)
        x = np.zeros_like(t)
        for f in (55, 65.4, 82.4, 110, 130.8):
            x += 2 * ((t * f) % 1) - 1
        x = _lowpass(x.astype(np.float32), 900)
        return _norm(x * _env(len(t), 0.01, 0.5), 0.6)
    if name == "tick":
        b = _RNG.standard_normal(n(0.02)) * _env(n(0.02), 0.0002, 0.003)
        return _norm(b, 0.5)
    if name == "sparkle":
        out = np.zeros(n(0.7), np.float32)
        for i, f in enumerate((2093, 2637, 3136, 4186)):
            t = _t(0.35)
            b = np.sin(2 * math.pi * f * t) * _env(len(t), 0.001, 0.08)
            st = n(i * 0.08)
            out[st: st + len(b)] += b
        return _norm(out, 0.35)
    if name == "slash":
        d = 0.25
        x = _bandsweep(n(d), 6000, 1200)
        return _norm(x * _env(n(d), 0.001, 0.08), 0.6)

    if name == "slap":
        b = _RNG.standard_normal(n(0.12)).astype(np.float32)
        b = _lowpass(b, 3500) - _lowpass(b, 600)
        thump = np.sin(2 * math.pi * 120 * _t(0.12)) * _env(n(0.12), 0.001, 0.03)
        return _norm(b * _env(len(b), 0.0008, 0.025) + 0.6 * thump, 0.8)
    if name == "drum":
        t = _t(1.0)
        f = 70 * np.exp(-t * 3) + 38
        body = np.sin(2 * math.pi * np.cumsum(f) / SR) * _env(len(t), 0.002, 0.35)
        skin = _lowpass(_RNG.standard_normal(len(t)).astype(np.float32), 700) * _env(len(t), 0.001, 0.08)
        return _norm(body + 0.4 * skin, 0.95)
    if name == "rustle":
        b = _lowpass(_RNG.standard_normal(n(0.25)).astype(np.float32), 5000)
        b = b * (0.5 + 0.5 * np.sin(np.linspace(0, 5 * math.pi, len(b)))) ** 2
        return _norm(b * np.sin(np.linspace(0, math.pi, len(b))), 0.4)
    raise KeyError(f"unbekannter SFX: {name}")


# --------------------------------------------------------------------------- Musik
def _pluck(freq: float, dur: float, decay: float = 0.996) -> np.ndarray:
    """Karplus-Strong Pizzicato."""
    nsamp = int(dur * SR)
    period = max(2, int(SR / freq))
    buf = _RNG.uniform(-1, 1, period).astype(np.float32)
    out = np.empty(nsamp, np.float32)
    for i in range(nsamp):
        j = i % period
        out[i] = buf[j]
        buf[j] = decay * 0.5 * (buf[j] + buf[(j + 1) % period])
    return out


def _note(midi: int) -> float:
    return 440.0 * 2 ** ((midi - 69) / 12)


MOODS = {
    # Akkord-Grundtöne (MIDI) + Arpeggio-Intervalle, BPM
    "playful": dict(bpm=116, prog=[57, 53, 48, 55], chord=[0, 3, 7, 12], major=[0, 4, 7, 12]),
    "dark": dict(bpm=84, prog=[50, 46, 48, 45], chord=[0, 3, 7, 10], major=[0, 3, 7, 10]),
}


def music(duration: float, mood: str = "playful") -> np.ndarray:
    m = MOODS[mood]
    beat = 60.0 / m["bpm"]
    eighth = beat / 2
    bar = beat * 4
    bars = int(duration / bar) + 2
    out = np.zeros(int((bars * bar + 2) * SR), np.float32)
    cache: dict[tuple, np.ndarray] = {}

    def add(sig, t, g):
        s = int(t * SR)
        e = min(len(out), s + len(sig))
        out[s:e] += sig[: e - s] * g

    pattern = [0, 2, 1, 3, 2, 1, 3, 2]
    for b in range(bars):
        root = m["prog"][b % len(m["prog"])]
        ints = m["major"] if root in (53, 48, 55) and mood == "playful" else m["chord"]
        for k in range(8):
            midi = root + 12 + ints[pattern[k] % len(ints)]
            key = (midi, "p")
            if key not in cache:
                cache[key] = _pluck(_note(midi), 0.5, 0.994)
            add(cache[key], b * bar + k * eighth, 0.35)
        # Bass
        key = (root - 12, "b")
        if key not in cache:
            cache[key] = _lowpass(_pluck(_note(root - 12), 1.2, 0.998), 400)
        add(cache[key], b * bar, 0.8)
        add(cache[key], b * bar + 2 * beat, 0.6)
        # Percussion: Kick auf 1 und 3, Shaker auf Offbeats
        kick = sfx("thud") * 0.35
        add(kick, b * bar, 1.0)
        add(kick, b * bar + 2 * beat, 0.8)
        for k in range(4):
            sh = _RNG.standard_normal(int(0.04 * SR)).astype(np.float32) * _env(int(0.04 * SR), 0.001, 0.01)
            add(sh * 0.25, b * bar + k * beat + eighth, 1.0)
    out = out[: int(duration * SR)]
    # Ein-/Ausblenden
    fade = int(0.5 * SR)
    out[:fade] *= np.linspace(0, 1, fade)
    out[-fade:] *= np.linspace(1, 0, fade)
    return _norm(out, 1.0)


# --------------------------------------------------------------------------- Mix
def place(track: np.ndarray, sig: np.ndarray, t: float, gain: float = 1.0) -> None:
    s = int(t * SR)
    if s >= len(track):
        return
    e = min(len(track), s + len(sig))
    track[s:e] += sig[: e - s] * gain


def envelope_per_frame(vo: np.ndarray, fps: int) -> np.ndarray:
    hop = SR // fps
    nfr = len(vo) // hop + 1
    env = np.zeros(nfr, np.float32)
    for i in range(nfr):
        seg = vo[i * hop: (i + 1) * hop]
        env[i] = float(np.sqrt(np.mean(seg ** 2))) if len(seg) else 0.0
    mx = env.max() or 1.0
    return env / mx
