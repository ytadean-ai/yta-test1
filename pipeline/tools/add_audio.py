"""Vertont ein stummes Video: Sprecher (Kokoro), Ambiente, SFX, Musik, Ducking.

Video-Stream wird 1:1 kopiert (kein Re-Encode). Plan als JSON:
{"voice":"am_michael","music":"dark","music_gain":0.12,
 "lines":[{"t":0.3,"max":2.9,"text":"..."}],
 "sfx":[{"t":1.0,"name":"rustle","gain":0.5}],
 "ambience":{"wind":0.5,"crowd":0.25}}
Aufruf: python tools/add_audio.py in.mp4 plan.json out.mp4
"""
import json, subprocess, sys, tempfile
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from engine import audio as A  # noqa: E402

SR = A.SR


def probe(path):
    out = subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                                   "-of", "default=nw=1:nk=1", str(path)], text=True)
    return float(out)


def wav(path, x):
    import wave
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((np.clip(x, -1, 1) * 32767).astype("<i2").tobytes())


def unwav(path):
    import wave
    with wave.open(str(path), "rb") as w:
        return np.frombuffer(w.readframes(w.getnframes()), "<i2").astype(np.float32) / 32767


def ffaf(x, af, tmp):
    wav(tmp / "a.wav", x)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(tmp / "a.wav"), "-af", af,
                    "-ar", str(SR), "-ac", "1", str(tmp / "b.wav")], check=True)
    return unwav(tmp / "b.wav")


def smooth(x, n):
    k = np.ones(n, np.float32) / n
    return np.convolve(x, k, "same")


def wind(n, lfo_hz=0.23):
    r = A._RNG.standard_normal(n).astype(np.float32)
    y = A._lowpass(r, 700) - A._lowpass(r, 120)
    t = np.arange(n) / SR
    return y * (0.55 + 0.45 * np.sin(2 * np.pi * lfo_hz * t + 1.0)) ** 1.5


def crowd(n):
    r = A._RNG.standard_normal(n).astype(np.float32)
    y = A._lowpass(r, 1800) - A._lowpass(r, 300)
    t = np.arange(n) / SR
    mod = 0.6 + 0.25 * np.sin(2 * np.pi * 3.1 * t) + 0.15 * np.sin(2 * np.pi * 5.7 * t + 2)
    return y * mod


def espeak(text, tmp, voice="mb-de6", wpm=175, pitch=45, amp=170):
    f = tmp / "e.wav"
    subprocess.run(["espeak-ng", "-v", voice, "-s", str(int(wpm)), "-p", str(pitch), "-a", str(amp),
                    text, "-w", str(f)], check=True)
    import wave
    with wave.open(str(f), "rb") as w:
        sr = w.getframerate()
        x = np.frombuffer(w.readframes(w.getnframes()), "<i2").astype(np.float32) / 32767
    if sr != SR:
        x = np.interp(np.arange(0, len(x), sr / SR), np.arange(len(x)), x).astype(np.float32)
    return A.trim_silence(x)


def main(vin, planf, vout):
    plan = json.loads(Path(planf).read_text())
    dur = probe(vin)
    n = int(dur * SR)
    tmp = Path(tempfile.mkdtemp())

    # Sprecher
    voice = np.zeros(n, np.float32)
    eng = plan.get("engine", "kokoro")
    v = A.Voice(ROOT / "models", plan.get("voice", "am_michael")) if eng == "kokoro" else None
    for ln in plan["lines"]:
        if eng == "espeak":
            base = plan.get("wpm", 175)
            wpm = ln.get("wpm", base)
            ev = dict(voice=plan.get("espeak_voice", "mb-de6"), pitch=ln.get("pitch", 45))
            s = espeak(ln["text"], tmp, wpm=wpm, **ev)
            if "max" in ln and len(s) / SR > ln["max"]:
                s = espeak(ln["text"], tmp, wpm=wpm * len(s) / SR / ln["max"], **ev)
            s = s * ln.get("gain", 1.0)
        else:
            s = v.say(ln["text"], 1.0)
            spd = max(1.0, (len(s) / SR) / ln["max"]) if "max" in ln else 1.0
            if spd > 1.0:
                s = v.say(ln["text"], min(spd, 1.4))
        print(f'{ln["t"]:5.2f}s  {len(s)/SR:4.2f}s  {ln["text"]}')
        A.place(voice, s, ln["t"], 1.0)
    voice = ffaf(voice, "highpass=f=90,equalizer=f=3000:t=q:w=1.2:g=3,"
                        "acompressor=threshold=-20dB:ratio=3:attack=5:release=80:makeup=3,"
                        "aecho=0.8:0.6:45:0.18", tmp)[:n]
    voice = np.pad(voice, (0, n - len(voice)))

    # Ambiente
    amb = plan.get("ambience", {})
    bed = np.zeros(n, np.float32)
    if amb.get("wind"):
        bed += A._norm(wind(n), 1.0) * amb["wind"]
    if amb.get("crowd"):
        bed += A._norm(crowd(n), 1.0) * amb["crowd"]
    # SFX
    fx = np.zeros(n, np.float32)
    for c in plan.get("sfx", []):
        A.place(fx, A.sfx(c["name"]), c["t"], c.get("gain", 0.6))
    # Musik
    mus = np.zeros(n, np.float32)
    if plan.get("music"):
        m = A.music(dur, plan["music"])[:n]
        mus[:len(m)] = m * plan.get("music_gain", 0.12)

    for a, b in plan.get("music_gaps", []):  # kurze Musikpause (Komik)
        g = np.ones(n, np.float32); i, j = int(a * SR), int(b * SR); r = int(0.05 * SR)
        g[i:j] = 0; g[i - r:i] = np.linspace(1, 0, r); g[j:j + r] = np.linspace(0, 1, r)
        mus *= g
    # Ducking unter Sprecher
    env = smooth(np.abs(voice), int(0.12 * SR))
    env = np.clip(env / (env.max() or 1) * 4, 0, 1)
    duck = 1 - 0.55 * env
    bg = (bed + mus) * duck
    mix = bg + fx * (1 - 0.3 * env) + voice * 1.0
    # Fades
    f = int(0.25 * SR)
    mix[:f] *= np.linspace(0, 1, f); mix[-f:] *= np.linspace(1, 0, f)

    wav(tmp / "mix.wav", mix / max(1.0, np.abs(mix).max() / 0.95))
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(vin), "-i", str(tmp / "mix.wav"),
                    "-map", "0:v:0", "-map", "1:a:0", "-c:v", "copy",
                    "-af", "loudnorm=I=-14:TP=-1.5:LRA=7", "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
                    "-shortest", str(vout)], check=True)
    print("ok", vout)


if __name__ == "__main__":
    main(*sys.argv[1:4])
