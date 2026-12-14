"""Zusatz-Effekte, abgeleitet aus Motion-Design-Techniken (Referenzvideo-Analyse):

Props  : document (scrollend + Text-Markierung), typebox (Typewriter), cursor, hand, ring,
         dotbanner (Punkt-Matrix-Titel mit Streu-Reveal), neon (Glow-Wort)
Overlay: Partikel-Übergang, Ring-Wipe, Panel-Fenster (Szene-in-Szene)
Alles Cairo/numpy, keine Assets.
"""
from __future__ import annotations

import math
import random

import cairo

from . import draw
from .draw import FONT, H, W, hexc

KINDS = {"document", "typebox", "cursor", "hand", "ring", "dotbanner", "neon"}


def _clamp(x, a=0.0, b=1.0):
    return max(a, min(b, x))


def _ease_io(t):
    t = _clamp(t)
    return t * t * (3 - 2 * t)


# ------------------------------------------------------------------ Props
def draw_kind(ctx, kind, lt, txt="", glow=None, spec=None):
    spec = spec or {}
    fn = {
        "document": _document, "typebox": _typebox, "cursor": _cursor, "hand": _hand,
        "ring": _ring, "dotbanner": _dotbanner, "neon": _neon,
    }.get(kind)
    if fn is None:
        raise KeyError(f"unbekannte Requisite: {kind}")
    fn(ctx, lt, txt, glow, spec)


def _document(ctx, lt, txt, glow, spec):
    """Blatt mit Zeilen. txt = echte Zeilen ('|' trennt), sonst Platzhalter-Balken.
    hl=[a,b]: Markierung läuft Zeile a..b (0.22 s/Zeile). scroll = px/s."""
    w, h = 520, 700
    parch = spec.get("skin", "parchment") == "parchment"
    draw.rrect(ctx, -w / 2, -h - 40, w, h, 18)
    draw.fs(ctx, draw.hexc("#EAD9AE") if parch else draw.hexc("#1E1F24"), 8)
    ctx.save()
    draw.rrect(ctx, -w / 2 + 8, -h - 32, w - 16, h - 16, 12)
    ctx.clip()
    ink = draw.hexc("#4A3A22") if parch else draw.hexc("#D5D7DD")
    bar = draw.hexc("#BFA974") if parch else draw.hexc("#3A3C44")
    lines = txt.split("|") if txt else []
    n = spec.get("n_lines", 18)
    scroll = spec.get("scroll", 0) * lt
    rnd = random.Random(5)
    lh = 52
    hl = spec.get("hl")
    hl_color = draw.hexc(glow or ("#FFD84D" if parch else "#4C8DFF"))
    for i in range(n):
        y = -h - 10 + i * lh - scroll % (n * lh) if scroll else -h - 10 + i * lh
        if y < -h - 40 or y > -40:
            continue
        txtline = lines[i] if i < len(lines) else None
        wl = rnd.uniform(0.55, 0.95) * (w - 90)
        if hl and hl[0] <= i <= hl[1]:
            p = _clamp((lt - spec.get("hl_t0", 0.3) - (i - hl[0]) * 0.22) / 0.22)
            if p > 0:
                ww = (w - 70) * p
                ctx.rectangle(-w / 2 + 35, y - 18, ww, 38)
                ctx.set_source_rgba(hl_color[0], hl_color[1], hl_color[2], 0.55)
                ctx.fill()
        if txtline:
            draw.text(ctx, txtline, -w / 2 + 40, y, 34, fill=ink, stroke=None, weight="Bold", anchor="left",
                      max_w=w - 80)
        else:
            draw.rrect(ctx, -w / 2 + 40, y - 7, wl, 14, 7)
            ctx.set_source_rgba(*bar)
            ctx.fill()
    ctx.restore()


def _typebox(ctx, lt, txt, glow, spec):
    """Eingabefeld mit Typewriter + blinkendem Cursor."""
    w, h = 820, 190
    parch = spec.get("skin", "dark") == "parchment"
    draw.rrect(ctx, -w / 2, -h - 40, w, h, 26)
    draw.fs(ctx, draw.hexc("#EAD9AE") if parch else draw.hexc("#26272D"), 7)
    cps = spec.get("cps", 16)
    shown = int(max(0.0, lt - spec.get("t0", 0.2)) * cps)
    s = txt[:shown]
    col = draw.hexc("#3B2A14") if parch else (1, 1, 1, 1)
    size = 50
    wd = draw.text_width(ctx, s, size, "Bold") if s else 0
    x0 = -w / 2 + 36
    if s:
        draw.text(ctx, s, x0, -h / 2 - 40, size, fill=col, stroke=None, weight="Bold", anchor="left", max_w=w - 100)
    if int(lt * 2.2) % 2 == 0 or shown < len(txt):
        cx = x0 + min(wd, w - 100) + 8
        draw.rrect(ctx, cx, -h / 2 - 40 - 28, 6, 56, 3)
        ctx.set_source_rgba(*col)
        ctx.fill()


def _cursor(ctx, lt, txt, glow, spec):
    """Pfeil-Cursor, Spitze im Ursprung. click=t: Klick-Ring + Eindrücken."""
    ct = spec.get("click")
    sc = 1.0
    if ct is not None and ct <= lt < ct + 0.18:
        sc = 0.86
    if ct is not None and ct <= lt < ct + 0.45:
        p = (lt - ct) / 0.45
        ctx.new_path()
        ctx.arc(0, 0, 20 + 70 * p, 0, 2 * math.pi)
        ctx.set_source_rgba(1, 1, 1, 0.7 * (1 - p))
        ctx.set_line_width(8)
        ctx.stroke()
    ctx.save()
    ctx.scale(sc * 2.4, sc * 2.4)
    draw.poly(ctx, [(0, 0), (0, 30), (8, 23), (14, 36), (20, 33), (14, 21), (25, 21)], (1, 1, 1, 1), 3.5)
    ctx.restore()


def _hand(ctx, lt, txt, glow, spec):
    """Greif-Hand: Handfläche + 4 Finger + Daumen; grab=True → Faust."""
    grab = spec.get("grab", False)
    ctx.save()
    ctx.scale(2.2, 2.2)
    fingers = [(-17, 0), (-6, -3), (5, -3), (16, 0)]
    for fx, fy in fingers:
        draw.rrect(ctx, fx - 5, -26 + (10 if grab else 0) + fy, 10, 28 - (10 if grab else 0), 5)
        draw.fs(ctx, (1, 1, 1, 1), 3.5)
    draw.rrect(ctx, -22, -6, 44, 36, 14)
    draw.fs(ctx, (1, 1, 1, 1), 3.5)
    draw.rrect(ctx, -30, 6, 14, 22, 7)
    draw.fs(ctx, (1, 1, 1, 1), 3.5)
    ctx.restore()


def _ring(ctx, lt, txt, glow, spec):
    """Leuchtender Spiral-Ring (Hintergrund-Energie)."""
    c = draw.hexc(glow or "#FF3B2E")
    cx, cy, R = 0, -330, spec.get("r", 330)
    for k, (rr, wd, sp) in enumerate([(R, 40, 1.4), (R * 0.82, 24, -1.9), (R * 0.64, 14, 2.6)]):
        a0 = lt * sp + k * 1.7
        for layer, (lw, al) in enumerate([(wd * 2.4, 0.08), (wd * 1.6, 0.16), (wd, 0.9), (wd * 0.35, 1.0)]):
            ctx.new_path()
            ctx.arc(cx, cy, rr, a0, a0 + math.pi * 1.35)
            col = c if layer < 3 else (1, 0.85, 0.7, 1)
            ctx.set_source_rgba(col[0], col[1], col[2], al)
            ctx.set_line_width(lw)
            ctx.set_line_cap(cairo.LINE_CAP_ROUND)
            ctx.stroke()


_DOT_CACHE: dict = {}


def _dot_mask(txt, size):
    key = (txt, size)
    if key in _DOT_CACHE:
        return _DOT_CACHE[key]
    pad = 10
    tmp = cairo.ImageSurface(cairo.FORMAT_A8, 10, 10)
    c = cairo.Context(tmp)
    c.select_font_face(f"{FONT} Black", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL)
    c.set_font_size(size)
    ext = c.text_extents(txt)
    sw, sh = int(ext.x_advance) + 2 * pad, int(size * 1.3) + 2 * pad
    surf = cairo.ImageSurface(cairo.FORMAT_A8, sw, sh)
    c = cairo.Context(surf)
    c.select_font_face(f"{FONT} Black", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL)
    c.set_font_size(size)
    c.move_to(pad, size + pad)
    c.set_source_rgba(0, 0, 0, 1)
    c.show_text(txt)
    surf.flush()
    data, stride = surf.get_data(), surf.get_stride()
    step = max(6, int(size / 14))
    pts = []
    for y in range(0, sh, step):
        for x in range(0, sw, step):
            if data[y * stride + x] > 128:
                pts.append((x - sw / 2, y - sh / 2))
    _DOT_CACHE[key] = (pts, step)
    return _DOT_CACHE[key]


def dot_text(ctx, txt, x, y, size, color, lt, scatter=0.7):
    """Punkt-Matrix-Text: Punkte fliegen aus zufälliger Streuung an ihren Platz."""
    pts, step = _dot_mask(txt, size)
    rnd = random.Random(hash(txt) & 0xFFFF)
    col = draw.hexc(color)
    for (px, py) in pts:
        d = rnd.uniform(0, 0.35)
        ang = rnd.uniform(0, 2 * math.pi)
        dist = rnd.uniform(150, 600)
        p = _ease_io((lt - d) / scatter)
        ox = math.cos(ang) * dist * (1 - p)
        oy = math.sin(ang) * dist * (1 - p)
        a = _clamp(p * 1.4)
        if a <= 0:
            continue
        glow = 0.5 + 0.5 * math.sin(lt * 5 + px * 0.05)
        ctx.new_path()
        ctx.arc(x + px + ox, y + py + oy, step * 0.46, 0, 2 * math.pi)
        ctx.set_source_rgba(col[0], col[1], col[2], a * (0.8 + 0.2 * glow))
        ctx.fill()


def _dotbanner(ctx, lt, txt, glow, spec):
    dot_text(ctx, txt, 0, -spec.get("h", 200), spec.get("size", 190), glow or "#FF8A4C", lt)


def neon_text(ctx, txt, x, y, size, color, lt, pop=True):
    c = draw.hexc(color)
    sc = draw.ease_back(_clamp(lt / 0.25)) if pop else 1.0
    if sc <= 0.01:
        return
    flick = 1.0 if lt > 0.5 else (0.6 + 0.4 * (int(lt * 30) % 2))
    ctx.save()
    ctx.translate(x, y)
    ctx.scale(sc, sc)
    ctx.select_font_face(f"{FONT} Black", cairo.FONT_SLANT_ITALIC, cairo.FONT_WEIGHT_NORMAL)
    ctx.set_font_size(size)
    ext = ctx.text_extents(txt)
    ctx.move_to(-ext.x_advance / 2, size * 0.36)
    ctx.text_path(txt)
    path = ctx.copy_path()
    for lw, al in [(size * 0.55, 0.05), (size * 0.38, 0.09), (size * 0.24, 0.16), (size * 0.12, 0.3)]:
        ctx.new_path()
        ctx.append_path(path)
        ctx.set_source_rgba(c[0], c[1], c[2], al * flick)
        ctx.set_line_width(lw)
        ctx.set_line_join(cairo.LINE_JOIN_ROUND)
        ctx.stroke()
    ctx.new_path()
    ctx.append_path(path)
    ctx.set_source_rgba(1, 0.92, 0.97, flick)
    ctx.fill()
    ctx.new_path()
    ctx.append_path(path)
    ctx.set_source_rgba(c[0], c[1], c[2], flick)
    ctx.set_line_width(size * 0.035)
    ctx.stroke()
    ctx.restore()


def _neon(ctx, lt, txt, glow, spec):
    neon_text(ctx, txt, 0, -spec.get("h", 200), spec.get("size", 130), glow or "#FF4FD8", lt)


# ------------------------------------------------------------------ Übergänge
def transition(ctx, kind, lt, fx, fy, color="#FF8A4C"):
    if kind == "particles":
        dur = 0.75
        if lt >= dur:
            return
        rnd = random.Random(42)
        c = draw.hexc(color)
        p = lt / dur
        for _ in range(170):
            ang = rnd.uniform(0, 2 * math.pi)
            sp = rnd.uniform(250, 1500)
            sw = rnd.uniform(-1.4, 1.4)
            r0 = rnd.uniform(0, 180)
            a = ang + sw * p
            d = r0 + sp * _ease_io(p) * 0.9
            x, y = fx + math.cos(a) * d, fy + math.sin(a) * d * 1.3
            s = rnd.uniform(3, 13) * (1 - p * 0.8)
            al = (1 - p) ** 1.3
            col = c if rnd.random() < 0.7 else (1, 1, 1, 1)
            ctx.new_path()
            ctx.arc(x, y, s, 0, 2 * math.pi)
            ctx.set_source_rgba(col[0], col[1], col[2], al)
            ctx.fill()
    elif kind == "ringwipe":
        dur = 0.55
        if lt >= dur:
            return
        p = lt / dur
        c = draw.hexc(color)
        r = 80 + 1700 * _ease_io(p)
        for lw, al in [(110, 0.10), (60, 0.25), (22, 0.9)]:
            ctx.new_path()
            ctx.arc(fx, fy, r, 0, 2 * math.pi)
            ctx.set_source_rgba(c[0], c[1], c[2], al * (1 - p))
            ctx.set_line_width(lw)
            ctx.stroke()


# ------------------------------------------------------------------ Panel
def composite_panel(ctx, sub: cairo.ImageSurface, pn: dict, lt: float):
    """Szene-in-Szene: Fenster mit Rundung, Rand, Schatten; slidet von unten ein."""
    w, h = pn.get("w", 900), pn.get("h", 640)
    x, y = pn.get("x", 540), pn.get("y", 470)
    zoom = pn.get("zoom", 1.0)
    fx, fy = pn.get("fx", 540), pn.get("fy", 1000)
    p = draw.ease_back(_clamp((lt - pn.get("delay", 0)) / 0.4))
    if p <= 0.01:
        return
    y = y + (1 - p) * 700
    s = w / W * zoom * 1.0
    ctx.save()
    draw.rrect(ctx, x - w / 2 + 12, y - h / 2 + 22, w, h, 36)
    ctx.set_source_rgba(0, 0, 0, 0.35)
    ctx.fill()
    draw.rrect(ctx, x - w / 2, y - h / 2, w, h, 36)
    ctx.save()
    ctx.clip_preserve()
    ctx.set_source_rgb(0.06, 0.06, 0.08)
    ctx.fill()
    ctx.translate(x, y)
    ctx.scale(s, s)
    ctx.translate(-fx, -fy)
    ctx.set_source_surface(sub, 0, 0)
    ctx.paint()
    ctx.restore()
    draw.rrect(ctx, x - w / 2, y - h / 2, w, h, 36)
    ctx.set_source_rgba(1, 1, 1, 0.85)
    ctx.set_line_width(7)
    ctx.stroke()
    ctx.restore()
