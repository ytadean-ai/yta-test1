#!/usr/bin/env python3
"""Vergleichsbild: dieselben Figuren (König + Soldat) in verschiedenen Zeichenstilen.

Alle Stile sind reiner Code (Cairo) – keine Assets, keine Kosten.
  python3 tools/styles_demo.py  -> build/styles.png
"""
import math
import random
import sys
from pathlib import Path

import cairo

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from engine import draw  # noqa: E402
from engine.draw import hexc  # noqa: E402

PW, PH = 540, 760
FLOOR_Y = 640
_orig_fs, _orig_arm, _orig_line, _orig_circle = draw.fs, draw._arm, draw.line, draw.circle


def reset():
    draw.fs, draw._arm, draw.line, draw.circle = _orig_fs, _orig_arm, _orig_line, _orig_circle


def figures(ctx, emo_k="happy", emo_s="angry"):
    draw.draw_actor(ctx, {"c": "king", "x": 170, "y": FLOOR_Y, "s": 0.95, "act": "idle", "emo": emo_k,
                          "hold": "goblet"}, 0.7)
    draw.draw_actor(ctx, {"c": "soldier", "x": 385, "y": FLOOR_Y, "s": 0.95, "face": -1, "act": "hold",
                          "emo": emo_s, "hold": "sword"}, 0.7)


def surface():
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, PW, PH)
    return s, cairo.Context(s)


def bg(ctx, top, bottom, floor):
    g = cairo.LinearGradient(0, 0, 0, FLOOR_Y)
    g.add_color_stop_rgba(0, *hexc(top))
    g.add_color_stop_rgba(1, *hexc(bottom))
    ctx.rectangle(0, 0, PW, FLOOR_Y)
    ctx.set_source(g)
    ctx.fill()
    ctx.rectangle(0, FLOOR_Y, PW, PH - FLOOR_Y)
    ctx.set_source_rgba(*hexc(floor))
    ctx.fill()


# ---------------------------------------------------------------- 1 Bohnenkopf (aktuell)
def style_bean():
    s, c = surface()
    bg(c, "#B0574F", "#9B4A43", "#6B4A33")
    figures(c)
    return s


# ---------------------------------------------------------------- 2 Flat ohne Konturen
def style_flat():
    s, c = surface()
    bg(c, "#2D3E66", "#3F5A8C", "#24324F")

    def fs(ctx, fill, lw=draw.LW, stroke=draw.OUT):
        if fill is not None:
            ctx.set_source_rgba(*fill)
            ctx.fill()
        elif lw:
            ctx.set_source_rgba(0.12, 0.1, 0.1, 1)
            ctx.set_line_width(lw)
            ctx.set_line_cap(cairo.LINE_CAP_ROUND)
            ctx.stroke()
        else:
            ctx.new_path()

    def arm(ctx, sh, hand, color):
        _orig_line(ctx, sh[0], sh[1], hand[0], hand[1], color, 20)
        _orig_circle(ctx, hand[0], hand[1], 13, draw.SKIN, 0)

    draw.fs, draw._arm = fs, arm
    # weicher Schatten
    for x in (170, 385):
        c.save()
        c.translate(x + 40, FLOOR_Y + 8)
        c.scale(1.4, 0.18)
        c.arc(0, 0, 100, 0, 2 * math.pi)
        c.set_source_rgba(0, 0, 0, 0.25)
        c.fill()
        c.restore()
    figures(c)
    reset()
    return s


# ---------------------------------------------------------------- 3 Scherenschnitt / Silhouette
def style_silhouette():
    s, c = surface()
    c.rectangle(0, 0, PW, PH)
    g = cairo.RadialGradient(PW / 2, 330, 40, PW / 2, 330, 520)
    g.add_color_stop_rgba(0, *hexc("#F6D69A"))
    g.add_color_stop_rgba(1, *hexc("#C9722E"))
    c.set_source(g)
    c.fill()
    fig, fc = surface()
    figures(fc, "neutral", "neutral")
    fig.flush()
    c.set_source_rgba(*hexc("#141010"))
    c.mask_surface(fig, 0, 0)
    c.rectangle(0, FLOOR_Y, PW, PH - FLOOR_Y)
    c.set_source_rgba(*hexc("#141010"))
    c.fill()
    for ex in (170 + 16 * 0.95 + 32 * 0.95, 385 - 16 * 0.95 - 32 * 0.95):
        draw.circle(c, ex, FLOOR_Y - 262 * 0.95 - 12, 6, (1, 0.95, 0.85, 1), 0)
    return s


# ---------------------------------------------------------------- 4 Handgezeichnet (Wackel-Linie)
def style_sketch():
    s, c = surface()
    c.rectangle(0, 0, PW, PH)
    c.set_source_rgba(*hexc("#F4EFE3"))
    c.fill()
    rnd = random.Random(3)
    for _ in range(900):
        c.rectangle(rnd.uniform(0, PW), rnd.uniform(0, PH), 1.5, 1.5)
        c.set_source_rgba(0, 0, 0, 0.05)
        c.fill()
    draw._orig_line = _orig_line

    def jitter_stroke(ctx, path, color, lw, amp):
        for k in range(2):
            ctx.new_path()
            first = True
            for typ, pts in path:
                if typ == cairo.PATH_CLOSE_PATH:
                    ctx.close_path()
                    continue
                x, y = pts[0] + rnd.uniform(-amp, amp), pts[1] + rnd.uniform(-amp, amp)
                if typ == cairo.PATH_MOVE_TO or first:
                    ctx.move_to(x, y)
                    first = False
                else:
                    ctx.line_to(x, y)
            ctx.set_source_rgba(*color[:3], 0.85)
            ctx.set_line_width(lw * (0.55 if k else 0.4))
            ctx.set_line_join(cairo.LINE_JOIN_ROUND)
            ctx.stroke()

    def fs(ctx, fill, lw=draw.LW, stroke=draw.OUT):
        path = list(ctx.copy_path_flat())
        if fill is not None:
            ctx.set_source_rgba(*fill[:3], 0.92)
            ctx.fill()
        else:
            ctx.new_path()
        if lw:
            jitter_stroke(ctx, path, (0.15, 0.13, 0.12, 1), lw, 2.2)

    draw.fs = fs
    c.move_to(0, FLOOR_Y)
    c.line_to(PW, FLOOR_Y)
    jitter_stroke(c, list(c.copy_path_flat()), (0.15, 0.13, 0.12, 1), 7, 2)
    figures(c)
    reset()
    return s


# ---------------------------------------------------------------- 5 Pixel-Art
def style_pixel():
    s, c = surface()
    hi, hc = surface()
    bg(hc, "#5E9BD6", "#A9D3F2", "#4E8A3A")
    for x in range(0, PW, 60):
        hc.rectangle(x, FLOOR_Y, 30, 30)
        hc.set_source_rgba(*hexc("#3F6F2E"))
        hc.fill()
    figures(hc)
    hi.flush()
    f = 7
    small = cairo.ImageSurface(cairo.FORMAT_ARGB32, PW // f, PH // f)
    sc = cairo.Context(small)
    sc.scale(1 / f, 1 / f)
    sc.set_source_surface(hi, 0, 0)
    sc.paint()
    c.scale(f, f)
    c.set_source_surface(small, 0, 0)
    c.get_source().set_filter(cairo.FILTER_NEAREST)
    c.paint()
    return s


# ---------------------------------------------------------------- 6 Wandteppich / Manuskript
PALETTE = [hexc(h) for h in ("#B5482E", "#D9A441", "#5E7A4A", "#3D4E7A", "#EDE0C4", "#6B4A2E", "#2B211A")]


def nearest(col):
    return min(PALETTE, key=lambda p: sum((p[i] - col[i]) ** 2 for i in range(3)))


def style_tapestry():
    s, c = surface()
    c.rectangle(0, 0, PW, PH)
    c.set_source_rgba(*hexc("#E9DDBF"))
    c.fill()
    for y in range(0, PH, 6):
        _orig_line(c, 0, y, PW, y, (0.6, 0.5, 0.35, 0.12), 1)
    for x in range(0, PW, 6):
        _orig_line(c, x, 0, x, PH, (0.6, 0.5, 0.35, 0.08), 1)
    # Bordüre
    for y0 in (40, PH - 40):
        for x in range(10, PW, 46):
            draw.poly(c, [(x, y0), (x + 18, y0 - 16), (x + 36, y0)], hexc("#B5482E"), 0)

    def fs(ctx, fill, lw=draw.LW, stroke=draw.OUT):
        if fill is not None:
            ctx.set_source_rgba(*nearest(fill))
            ctx.fill_preserve()
        ctx.set_source_rgba(*hexc("#4A3020"))
        ctx.set_line_width(max(3, lw * 0.6))
        ctx.set_dash([7, 5])
        ctx.stroke()
        ctx.set_dash([])

    def arm(ctx, sh, hand, color):
        _orig_line(ctx, sh[0], sh[1], hand[0], hand[1], nearest(color), 18)
        _orig_circle(ctx, hand[0], hand[1], 13, nearest(draw.SKIN), 0)

    draw.fs, draw._arm = fs, arm
    figures(c)
    reset()
    return s


# ---------------------------------------------------------------- 7 Kugel-Figuren
def style_ball():
    s, c = surface()
    bg(c, "#8CC4E6", "#D7ECF7", "#7FA650")

    def ball(x, col_top, col_bot, hat, emo, face):
        y = FLOOR_Y - 120
        c.save()
        c.translate(x, y)
        c.new_path()
        c.arc(0, 0, 115, 0, 2 * math.pi)
        c.save()
        c.clip_preserve()
        c.set_source_rgba(*hexc(col_bot))
        c.fill()
        c.rectangle(-120, -120, 240, 120)
        c.set_source_rgba(*hexc(col_top))
        c.fill()
        c.restore()
        c.new_path()
        c.arc(0, 0, 115, 0, 2 * math.pi)
        draw.fs(c, None, 8)
        for ex in (-30, 30):
            draw.circle(c, ex + face * 25, -15, 24, (1, 1, 1, 1), 6)
            draw.circle(c, ex + face * 32, -15, 9, draw.OUT, 0)
        if emo == "angry":
            for ex in (-30, 30):
                sx = 1 if ex > 0 else -1
                _orig_line(c, ex + face * 25 - 22, -52 + sx * 8, ex + face * 25 + 22, -52 - sx * 8, draw.OUT, 8)
        if hat == "crown":
            draw.poly(c, [(-50, -100), (-55, -160), (-25, -125), (0, -170), (25, -125), (55, -160), (50, -100)],
                      hexc("#F2C14E"))
        else:
            c.new_path()
            c.arc(0, -70, 85, math.pi, 2 * math.pi)
            c.close_path()
            draw.fs(c, hexc("#9AA0A6"))
        c.restore()

    ball(160, "#FFFFFF", "#B23A3A", "crown", "happy", 1)
    ball(390, "#6B7A3A", "#4E5A2A", "helmet", "angry", -1)
    return s


STYLES = [
    ("1 BOHNENKOPF (AKTUELL)", style_bean),
    ("2 FLAT, OHNE KONTUR", style_flat),
    ("3 SCHERENSCHNITT", style_silhouette),
    ("4 HANDGEZEICHNET", style_sketch),
    ("5 PIXEL-ART", style_pixel),
    ("6 WANDTEPPICH", style_tapestry),
    ("7 KUGEL-FIGUREN", style_ball),
]


def main():
    cols, rows = 4, 2
    sheet = cairo.ImageSurface(cairo.FORMAT_RGB24, cols * PW, rows * (PH + 90))
    c = cairo.Context(sheet)
    c.set_source_rgb(0.1, 0.1, 0.12)
    c.paint()
    for i, (name, fn) in enumerate(STYLES):
        col, row = i % cols, i // cols
        x0, y0 = col * PW, row * (PH + 90)
        panel = fn()
        c.set_source_surface(panel, x0, y0 + 90)
        c.paint()
        draw.text(c, name, x0 + PW / 2, y0 + 45, 40, max_w=PW - 30)
    out = ROOT / "build" / "styles.png"
    out.parent.mkdir(exist_ok=True)
    sheet.write_to_png(str(out))
    print(out)


if __name__ == "__main__":
    main()
