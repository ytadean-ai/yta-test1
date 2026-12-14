"""Timeline, Kamera, Untertitel, Mix und Encoding (ffmpeg)."""
from __future__ import annotations

import hashlib
import json
import math
import re
import subprocess
import wave
from dataclasses import dataclass, field
from pathlib import Path

import cairo
import numpy as np

from . import audio, draw, fx
from .draw import H, W, hexc

FPS = 30
CAPTION_Y = 1590
BASE_ZOOM = 1.28  # Welt-Zoom: Figuren größer, Boden bleibt fix
YELLOW = hexc("#FFD84D")

AUTO_SFX = {  # Aktion -> (sfx, Offset s)
    "eat": ("chomp", 0.05),
    "drink": ("gulp", 0.45),
    "choke": ("cough", 0.1),
    "fall": ("thud", 0.38),
}


@dataclass
class Shot:
    spec: dict
    t0: float
    t1: float


@dataclass
class Word:
    text: str
    t0: float
    t1: float


@dataclass
class Timeline:
    shots: list[Shot] = field(default_factory=list)
    words: list[Word] = field(default_factory=list)
    chunks: list[list[Word]] = field(default_factory=list)
    vo: np.ndarray | None = None
    duration: float = 0.0


# ----------------------------------------------------------------- TTS + Timing
def _tts_cached(voice: audio.Voice, text: str, speed: float, cache: Path) -> np.ndarray:
    key = hashlib.sha1(f"{voice.voice}|{speed:.3f}|{text}".encode()).hexdigest()[:16]
    f = cache / f"{key}.npy"
    if f.exists():
        return np.load(f)
    x = voice.say(text, speed)
    np.save(f, x)
    return x


def build_timeline(ep: dict, voice: audio.Voice, cache: Path) -> Timeline:
    cache.mkdir(parents=True, exist_ok=True)
    speed = ep.get("speed", 1.05)
    beats = ep["beats"]

    def synth(sp):
        return [_tts_cached(voice, " ".join(w for w in b["vo"].split() if w != "|"), sp, cache) for b in beats]

    clips = synth(speed)
    target = ep.get("target_seconds")
    if target:
        pauses = sum(b.get("pause", 0.12) for b in beats[1:])
        speech = sum(len(c) for c in clips) / audio.SR
        want = target - pauses - 0.2
        if want > 0 and abs(speech - want) / want > 0.04:
            speed = max(0.88, min(1.3, speed * speech / want))
            clips = synth(speed)
    tl = Timeline()
    cursor = 0.0
    parts = []
    for i, (b, clip) in enumerate(zip(beats, clips)):
        pause = b.get("pause", 0.12) if i > 0 else 0.0
        b_start = cursor
        s_start = cursor + pause
        dur = len(clip) / audio.SR
        b_end = s_start + dur
        parts.append((s_start, clip))
        # Wörter proportional zur Länge verteilen; "|" im Text markiert einen Schnitt
        raw = b["vo"].split()
        words, cut_idx = [], []
        for w in raw:
            if w == "|":
                cut_idx.append(len(words))
                continue
            words.append(w)
        weights = [len(re.sub(r"[^\w]", "", w)) + 2.5 + (3 if re.search(r"[.,!?…:]$", w) else 0) for w in words]
        tw = sum(weights)
        wt = s_start
        bwords = []
        for w, g in zip(words, weights):
            d = dur * g / tw
            bwords.append(Word(w, wt, wt + d))
            wt += d
        # Shots
        shots = b.get("shots") or [{}]
        if cut_idx and len(cut_idx) == len(shots) - 1:
            bounds = [b_start] + [bwords[i].t0 - 0.06 for i in cut_idx] + [b_end]
        else:
            ws = [s.get("w", 1.0) for s in shots]
            tot = sum(ws)
            bounds = [b_start]
            for w in ws:
                bounds.append(bounds[-1] + (b_end - b_start) * w / tot)
        for k, s in enumerate(shots):
            tl.shots.append(Shot(s, bounds[k], bounds[k + 1]))
        tl.words += bwords
        tl.chunks += _chunk(bwords)
        cursor = b_end
    tl.duration = cursor + ep.get("tail", 0.25)
    vo = np.zeros(int((tl.duration + 0.5) * audio.SR), np.float32)
    for st, clip in parts:
        audio.place(vo, clip, st)
    tl.vo = vo
    tl.speed = speed  # type: ignore[attr-defined]
    return tl


def _chunk(words: list[Word], maxw: int = 3) -> list[list[Word]]:
    out, cur = [], []
    for w in words:
        cur.append(w)
        if len(cur) >= maxw or re.search(r"[.,!?…:;]$", w.text):
            out.append(cur)
            cur = []
    if cur:
        out.append(cur)
    return out


# ----------------------------------------------------------------- Audio-Mix
def build_mix(ep: dict, tl: Timeline) -> np.ndarray:
    n = len(tl.vo)
    mix = tl.vo.copy() * 1.0
    mood = ep.get("music", "playful")
    if mood != "none":
        m = audio.music(n / audio.SR, mood)
        mix += m[:n] * ep.get("music_gain", 0.11)
    for i, sh in enumerate(tl.shots):
        s = sh.spec
        if i > 0 and s.get("whoosh", True):
            audio.place(mix, audio.sfx("whoosh"), sh.t0 - 0.08, 0.22)
        for a in s.get("actors", []):
            d = a.get("delay", 0.0)
            if a.get("enter") == "pop":
                audio.place(mix, audio.sfx("pop"), sh.t0 + d, 0.35)
            act = a.get("act")
            if act in AUTO_SFX and not a.get("silent"):
                name, off = AUTO_SFX[act]
                audio.place(mix, audio.sfx(name), sh.t0 + d + off, 0.45)
        for p in s.get("props", []):
            if p.get("anim") == "pop":
                audio.place(mix, audio.sfx("pop"), sh.t0 + p.get("delay", 0), 0.3)
            if p.get("anim") == "drop":
                audio.place(mix, audio.sfx("thud"), sh.t0 + p.get("delay", 0) + 0.28, 0.6)
        if s.get("label"):
            audio.place(mix, audio.sfx("pop"), sh.t0 + 0.02, 0.3)
        for e in s.get("sfx", []):
            name, _, off = e.partition("@")
            audio.place(mix, audio.sfx(name), sh.t0 + float(off or 0), 0.5)
    peak = np.max(np.abs(mix)) or 1.0
    return (mix / peak * 0.9).astype(np.float32)


def write_wav(path: Path, x: np.ndarray):
    pcm = (np.clip(x, -1, 1) * 32767).astype(np.int16)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(audio.SR)
        w.writeframes(pcm.tobytes())


# ----------------------------------------------------------------- Kamera
def camera(spec: dict, lt: float, dur: float):
    cam = spec.get("cam", {})
    typ = cam.get("type", "push")
    fx, fy = cam.get("fx", 540), cam.get("fy", 1120)
    z = 1.0
    ox = oy = 0.0
    p = min(1.0, lt / max(dur, 0.01))
    if typ == "push":
        z = 1.0 + (cam.get("zoom", 1.1) - 1.0) * p
    elif typ == "pull":
        z = cam.get("zoom", 1.15) - (cam.get("zoom", 1.15) - 1.0) * p
    elif typ == "punch":
        zt = cam.get("zoom", 1.35)
        z = 1.0 + (zt - 1.0) * draw.ease_out(min(1, lt / 0.18)) + 0.03 * p
    elif typ == "pan":
        dx = cam.get("dx", 160)
        z = cam.get("zoom", 1.18)
        ox = -dx + 2 * dx * p
    elif typ == "static":
        z = cam.get("zoom", 1.0)
    # Mini-Punch an jedem Schnitt
    z *= 1.0 + 0.04 * (1 - draw.ease_out(min(1, lt / 0.14)))
    if spec.get("shake"):
        k = max(0.0, 1 - lt / 0.35)
        ox += math.sin(lt * 70) * 22 * k
        oy += math.cos(lt * 63) * 18 * k
    return fx, fy, z, ox, oy


# ----------------------------------------------------------------- Overlays
def cam_fx(spec):
    return spec.get("cam", {}).get("fx", 540)


def cam_fy(spec):
    return spec.get("cam", {}).get("fy", 1000)


def draw_label(ctx, label: str, lt: float, style: str = "outline", color=None):
    sc = draw.ease_back(min(1, lt / 0.25))
    if sc <= 0.01:
        return
    lines = label.split("|")
    if style == "neon":
        for i, ln in enumerate(lines):
            fx.neon_text(ctx, ln, W / 2, 300 + i * 120, 100, color or "#FF4FD8", lt)
        return
    if style == "dots":
        for i, ln in enumerate(lines):
            fx.dot_text(ctx, ln, W / 2, 300 + i * 140, 130, color or "#FF8A4C", lt)
        return
    ctx.save()
    ctx.translate(W / 2, 300)
    ctx.scale(sc, sc)
    for i, ln in enumerate(lines):
        draw.text(ctx, ln, 0, i * 100, 86, fill=(1, 1, 1, 1), max_w=980)
    ctx.restore()


def draw_caption_pill(ctx, chunk: list[Word], t: float):
    """Kompakte Untertitel: dunkle Pille, Kleinbuchstaben, aktives Wort hell, Rest gedimmt."""
    words = [w.text.lower() for w in chunk]
    size = 58
    space = 18
    widths = [draw.text_width(ctx, w, size, "SemiBold") for w in words]
    total = sum(widths) + space * (len(words) - 1)
    pw, ph = total + 80, 100
    lt = t - chunk[0].t0
    sc = 0.9 + 0.1 * draw.ease_back(min(1, lt / 0.12))
    ctx.save()
    ctx.translate(W / 2, CAPTION_Y)
    ctx.scale(sc, sc)
    draw.rrect(ctx, -pw / 2, -ph / 2, pw, ph, 30)
    ctx.set_source_rgba(0.05, 0.05, 0.07, 0.82)
    ctx.fill()
    x = -total / 2
    for w, ww, word in zip(words, widths, chunk):
        active = word.t0 <= t < word.t1 + 0.05
        draw.text(ctx, w, x, 0, size, fill=(1, 1, 1, 1) if active else (0.72, 0.72, 0.76, 1), stroke=None,
                  weight="SemiBold", anchor="left")
        x += ww + space
    ctx.restore()


def draw_caption(ctx, chunk: list[Word], t: float):
    words = [w.text.upper() for w in chunk]
    size = 96
    space = 26
    widths = [draw.text_width(ctx, w, size) for w in words]
    total = sum(widths) + space * (len(words) - 1)
    if total > 980:
        f = 980 / total
        size *= f
        widths = [w * f for w in widths]
        space *= f
        total = 980
    lt = t - chunk[0].t0
    sc = 0.85 + 0.15 * draw.ease_back(min(1, lt / 0.12))
    ctx.save()
    ctx.translate(W / 2, CAPTION_Y)
    ctx.scale(sc, sc)
    x = -total / 2
    for w, ww, word in zip(words, widths, chunk):
        active = word.t0 <= t < word.t1 + 0.05
        draw.text(ctx, w, x, 0, size, fill=YELLOW if active else (1, 1, 1, 1), anchor="left", slw=size * 0.2)
        x += ww + space
    ctx.restore()


def vignette() -> cairo.ImageSurface:
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
    c = cairo.Context(s)
    g = cairo.RadialGradient(W / 2, H / 2, 500, W / 2, H / 2, 1250)
    g.add_color_stop_rgba(0, 0, 0, 0, 0)
    g.add_color_stop_rgba(1, 0, 0, 0, 0.38)
    c.set_source(g)
    c.paint()
    return s


# ----------------------------------------------------------------- Rendern
class Renderer:
    def __init__(self, tl: Timeline, caption: str = "bold"):
        self.caption = caption
        self.tl = tl
        self.bg_cache: dict[tuple, cairo.ImageSurface] = {}
        self.vig = vignette()
        self.env = audio.envelope_per_frame(tl.vo, FPS)
        self.surface = cairo.ImageSurface(cairo.FORMAT_RGB24, W, H)

    def bg(self, name, param):
        key = (name, param)
        if key not in self.bg_cache:
            s = cairo.ImageSurface(cairo.FORMAT_RGB24, W, H)
            draw.draw_set(cairo.Context(s), name, param)
            self.bg_cache[key] = s
        return self.bg_cache[key]

    def paint_scene(self, ctx, spec, lt, t):
        ctx.set_source_surface(self.bg(spec.get("set", "burst"), spec.get("param", "")), 0, 0)
        ctx.paint()
        fi = min(len(self.env) - 1, int(t * FPS))
        mouth = float(self.env[fi])
        items = [(p.get("z", 1), 1, i, p) for i, p in enumerate(spec.get("props", []))]
        items += [(a.get("z", 0), 0, i, a) for i, a in enumerate(spec.get("actors", []))]
        for _, kind, i, it in sorted(items, key=lambda x: (x[0], x[1], x[2])):
            if kind == 1:
                draw.draw_prop(ctx, it, lt)
            else:
                m = mouth if it.get("talk") else 0.0
                draw.draw_actor(ctx, it, lt, mouth=m, seed=i * 1.7)

    def frame(self, t: float) -> cairo.ImageSurface:
        tl = self.tl
        sh = next((s for s in tl.shots if s.t0 <= t < s.t1), tl.shots[-1])
        spec, lt, dur = sh.spec, t - sh.t0, sh.t1 - sh.t0
        ctx = cairo.Context(self.surface)
        ctx.set_source_rgb(0, 0, 0)
        ctx.paint()
        cfx, cfy, z, ox, oy = camera(spec, lt, dur)
        ctx.save()
        b = spec.get("base", BASE_ZOOM)
        ctx.translate(540, draw.FLOOR)
        ctx.scale(b, b)
        ctx.translate(-540, -draw.FLOOR)
        ctx.translate(cfx + ox, cfy + oy)
        ctx.scale(z, z)
        ctx.translate(-cfx, -cfy)
        self.paint_scene(ctx, spec, lt, t)
        ctx.restore()
        tr = spec.get("trans")
        if tr:
            fx.transition(ctx, tr, lt, cam_fx(spec), cam_fy(spec), spec.get("trans_color", "#FF8A4C"))
        for pn in spec.get("panels", []):
            sub = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
            sctx = cairo.Context(sub)
            self.paint_scene(sctx, pn, lt, t)
            fx.composite_panel(ctx, sub, pn, lt)
        ctx.set_source_surface(self.vig, 0, 0)
        ctx.paint()
        if spec.get("label"):
            draw_label(ctx, spec["label"], lt, spec.get("label_style", "outline"), spec.get("label_color"))
        if spec.get("flash"):
            a = max(0.0, 1 - lt / 0.3)
            if a > 0:
                ctx.set_source_rgba(1, 1, 1, a)
                ctx.paint()
        ch = next((c for c in tl.chunks if c[0].t0 <= t < c[-1].t1 + 0.08), None)
        if ch and not spec.get("no_captions"):
            (draw_caption_pill if self.caption == "pill" else draw_caption)(ctx, ch, t)
        self.surface.flush()
        return self.surface


def render_video(ep: dict, root: Path, out: Path, preview: float | None = None, stills: list[float] | None = None):
    model_dir = root / "models"
    voice = audio.Voice(model_dir, ep.get("voice", "am_michael"), ep.get("lang", "en-us"))
    build = root / "build" / out.stem
    build.mkdir(parents=True, exist_ok=True)
    tl = build_timeline(ep, voice, root / "build" / "_tts_cache")
    mix = build_mix(ep, tl)
    wav = build / "mix.wav"
    write_wav(wav, mix)
    (build / "timeline.json").write_text(json.dumps({
        "duration": tl.duration, "speed": getattr(tl, "speed", None),
        "shots": [{"t0": round(s.t0, 2), "t1": round(s.t1, 2), "set": s.spec.get("set")} for s in tl.shots],
    }, indent=1))
    r = Renderer(tl, ep.get("caption", "bold"))
    if stills:
        for t in stills:
            r.frame(t).write_to_png(str(build / f"still_{t:05.1f}.png"))
        return tl
    dur = min(tl.duration, preview) if preview else tl.duration
    nfr = int(dur * FPS)
    cmd = ["ffmpeg", "-y", "-loglevel", "error",
           "-f", "rawvideo", "-pix_fmt", "bgra", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
           "-i", str(wav),
           "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
           "-af", "loudnorm=I=-14:TP=-1.5:LRA=11", "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
           "-t", f"{dur:.3f}", "-movflags", "+faststart", str(out)]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for f in range(nfr):
        surf = r.frame(f / FPS)
        proc.stdin.write(bytes(surf.get_data()))
    proc.stdin.close()
    proc.wait()
    if proc.returncode:
        raise RuntimeError("ffmpeg fehlgeschlagen")
    return tl
