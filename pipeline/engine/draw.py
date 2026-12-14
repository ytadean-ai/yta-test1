"""Zeichnen mit Cairo: Figuren (Bohnenkopf-Stil), Requisiten, Kulissen, Text.

Eigenes Design (kein Nachbau fremder Figuren). Koordinaten: Canvas 1080x1920,
Figuren-Ursprung = Mitte zwischen den Füßen.
"""
from __future__ import annotations

import math
import random

import cairo

W, H = 1080, 1920
FLOOR = 1340
OUT = (0.08, 0.08, 0.09)
LW = 7

FONT = "Inter"


def hexc(h: str, a: float = 1.0):
    h = h.lstrip("#")
    return (int(h[0:2], 16) / 255, int(h[2:4], 16) / 255, int(h[4:6], 16) / 255, a)


def mix(c1, c2, t):
    return tuple(c1[i] * (1 - t) + c2[i] * t for i in range(3)) + (1.0,)


def ease_out(t):
    t = max(0.0, min(1.0, t))
    return 1 - (1 - t) ** 3


def ease_back(t):
    t = max(0.0, min(1.0, t))
    c1, c3 = 1.70158, 2.70158
    return 1 + c3 * (t - 1) ** 3 + c1 * (t - 1) ** 2


# ----------------------------------------------------------------- Primitive
def rrect(ctx, x, y, w, h, r):
    r = min(r, w / 2, h / 2)
    ctx.new_sub_path()
    ctx.arc(x + w - r, y + r, r, -math.pi / 2, 0)
    ctx.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    ctx.arc(x + r, y + h - r, r, math.pi / 2, math.pi)
    ctx.arc(x + r, y + r, r, math.pi, 1.5 * math.pi)
    ctx.close_path()


def fs(ctx, fill, lw=LW, stroke=OUT):
    """fill + stroke des aktuellen Pfads."""
    if fill is not None:
        ctx.set_source_rgba(*fill)
        if lw:
            ctx.fill_preserve()
        else:
            ctx.fill()
    if lw:
        ctx.set_source_rgba(*stroke)
        ctx.set_line_width(lw)
        ctx.set_line_join(cairo.LINE_JOIN_ROUND)
        ctx.set_line_cap(cairo.LINE_CAP_ROUND)
        ctx.stroke()


def circle(ctx, x, y, r, fill, lw=LW):
    ctx.new_path()
    ctx.arc(x, y, r, 0, 2 * math.pi)
    fs(ctx, fill, lw)


def line(ctx, x1, y1, x2, y2, color=OUT, lw=LW):
    ctx.new_path()
    ctx.move_to(x1, y1)
    ctx.line_to(x2, y2)
    ctx.set_source_rgba(*color)
    ctx.set_line_width(lw)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.stroke()


def poly(ctx, pts, fill, lw=LW):
    ctx.new_path()
    ctx.move_to(*pts[0])
    for p in pts[1:]:
        ctx.line_to(*p)
    ctx.close_path()
    fs(ctx, fill, lw)


def text(ctx, s, x, y, size, fill=(1, 1, 1, 1), stroke=OUT, slw=None, weight="Black",
         anchor="center", max_w=None):
    """Text mit Kontur. Gibt Breite zurück."""
    ctx.save()
    ctx.select_font_face(f"{FONT} {weight}", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL)
    ctx.set_font_size(size)
    ext = ctx.text_extents(s)
    if max_w and ext.x_advance > max_w:
        size = size * max_w / ext.x_advance
        ctx.set_font_size(size)
        ext = ctx.text_extents(s)
    if anchor == "center":
        tx = x - ext.x_advance / 2
    elif anchor == "left":
        tx = x
    else:
        tx = x - ext.x_advance
    ty = y + size * 0.36
    ctx.new_path()
    ctx.move_to(tx, ty)
    ctx.text_path(s)
    if stroke is not None:
        ctx.set_source_rgba(*stroke)
        ctx.set_line_width(slw if slw is not None else size * 0.16)
        ctx.set_line_join(cairo.LINE_JOIN_ROUND)
        ctx.stroke_preserve()
    ctx.set_source_rgba(*fill)
    ctx.fill()
    ctx.restore()
    return ext.x_advance


def text_width(ctx, s, size, weight="Black"):
    ctx.save()
    ctx.select_font_face(f"{FONT} {weight}", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL)
    ctx.set_font_size(size)
    w = ctx.text_extents(s).x_advance
    ctx.restore()
    return w


# ----------------------------------------------------------------- Figuren
SKIN = hexc("#F3D3B3")
GREEN_SKIN = hexc("#B6D98A")

CAST = {
    # name: outfit, trim, hat, extras
    "king": dict(outfit="#B23A3A", trim="#E8B84A", hat="crown", beard="#7A4A2A"),
    "queen": dict(outfit="#6A3FA0", trim="#E8B84A", hat="crown", hair="#5A3420"),
    "taster": dict(outfit="#8A6A45", trim="#5C4630", hat="cap"),
    "chef": dict(outfit="#F2F2F2", trim="#C9C9C9", hat="chef", mustache="#3A2A1A"),
    "assassin": dict(outfit="#2E2F3A", trim="#1C1D24", hat="hood"),
    "soldier": dict(outfit="#6B7A3A", trim="#4E5A2A", hat="helmet"),
    "emperor": dict(outfit="#F1ECE0", trim="#8E2B2B", hat="laurel"),
    "servant": dict(outfit="#5B7FA6", trim="#3E5C80", hat="none"),
    "doctor": dict(outfit="#2B2B2B", trim="#555555", hat="tophat", beard="#6E6E6E"),
    "prisoner": dict(outfit="#D9D2BF", trim="#555555", hat="none", stripes=True),
    "mithridates": dict(outfit="#5A3D8C", trim="#E8B84A", hat="tiara", beard="#2A1C10"),
    "guard": dict(outfit="#8E2B2B", trim="#B9B9B9", hat="helmet"),
    "peasant": dict(outfit="#9C8B5E", trim="#6F6241", hat="none"),
    "wizard": dict(outfit="#3B4F9E", trim="#E8D36A", hat="wizard", beard="#EDEDED"),
}

# Handpositionen relativ zum Fußpunkt (Blickrichtung +x)
POSE = {
    "down": ((-72, -45), (72, -45)),
    "hips": ((-62, -88), (62, -88)),
    "up": ((-95, -285), (95, -285)),
    "mouth": ((-72, -45), (18, -200)),
    "neck": ((-22, -158), (22, -158)),
    "point": ((-72, -45), (165, -175)),
    "hold": ((-72, -45), (100, -110)),
    "hold2": ((-95, -110), (95, -110)),
    "shrug": ((-110, -150), (110, -150)),
    "think": ((-62, -88), (40, -190)),
}

HELD = {"drumstick", "goblet", "bottle", "sword", "horn", "stone", "scroll", "coin", "spoon", "knife",
        "magnifier", "torch"}


def _lerp(a, b, t):
    return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)


def actor_pose(act: str, lt: float, seed: float):
    """Liefert (pose_l, pose_r, bob_y, shake_x, rot, extra) für Aktion zur lokalen Zeit lt."""
    bob = math.sin(lt * 4.2 + seed) * 4
    shake = 0.0
    rot = 0.0
    L, R = POSE["down"]
    if act in ("idle", "talk"):
        sw = math.sin(lt * 3 + seed) * 6
        L, R = (L[0], L[1] + sw), (R[0], R[1] - sw)
        if act == "talk":
            ph = (math.sin(lt * 5 + seed) + 1) / 2
            R = _lerp(POSE["down"][1], (110, -170), ph)
    elif act == "eat":
        ph = (math.sin(lt * 7) + 1) / 2
        L = POSE["down"][0]
        R = _lerp(POSE["hold"][1], POSE["mouth"][1], ph)
    elif act == "drink":
        ph = ease_out(min(1, lt / 0.5))
        L = POSE["down"][0]
        R = _lerp(POSE["hold"][1], (30, -205), ph)
        rot = -0.06 * ph
    elif act == "choke":
        L, R = POSE["neck"]
        shake = math.sin(lt * 60) * 6
    elif act in ("fall", "dead"):
        L, R = POSE["up"] if act == "fall" else POSE["down"]
        p = 1.0 if act == "dead" else ease_out(min(1, lt / 0.45))
        rot = -math.pi / 2 * p
        bob = 0
    elif act == "panic":
        L, R = POSE["up"]
        shake = math.sin(lt * 50) * 9
        bob = abs(math.sin(lt * 14)) * -18
    elif act == "cheer":
        L, R = POSE["up"]
        bob = abs(math.sin(lt * 9)) * -30
    elif act == "point":
        L, R = POSE["point"]
    elif act == "hold":
        L, R = POSE["hold"]
    elif act == "hold2":
        L, R = POSE["hold2"]
    elif act == "shrug":
        L, R = POSE["shrug"]
        bob = math.sin(lt * 6) * 5
    elif act == "think":
        L, R = POSE["think"]
    elif act == "sneak":
        L, R = (-70, -120), (60, -120)
        bob = abs(math.sin(lt * 7)) * -14
        rot = 0.12
    elif act == "swing":
        ph = (math.sin(lt * 9) + 1) / 2
        L = POSE["down"][0]
        R = _lerp((60, -270), (150, -90), ph)
    return L, R, bob, shake, rot


def draw_actor(ctx, spec: dict, lt: float, mouth: float = 0.0, seed: float = 0.0):
    """spec: c, x, y, s, face, act, emo, hold, enter, label"""
    look = CAST.get(spec.get("c", "peasant"), CAST["peasant"])
    x, y = spec.get("x", 540), spec.get("y", FLOOR)
    s = spec.get("s", 1.0)
    face = spec.get("face", 1)
    act = spec.get("act", "idle")
    emo = spec.get("emo", "neutral")
    delay = spec.get("delay", 0.0)
    lt = lt - delay
    if lt < 0:
        return
    # Auftritt
    enter = spec.get("enter")
    sc = 1.0
    if enter == "pop":
        sc = ease_back(min(1, lt / 0.28))
    elif enter in ("left", "right"):
        p = ease_out(min(1, lt / 0.4))
        off = (-700 if enter == "left" else 700) * (1 - p)
        x += off
    elif enter == "drop":
        p = ease_out(min(1, lt / 0.35))
        y -= 1200 * (1 - p)
    if sc <= 0.01:
        return

    L, R, bob, shake, rot = actor_pose(act, lt, seed)
    if act in ("fall", "dead"):
        emo = "dead" if (act == "dead" or lt > 0.3) else "scared"
    if act == "choke":
        emo = "sick"

    body = hexc(look["outfit"])
    trim = hexc(look["trim"])
    skin = SKIN
    if emo == "sick":
        skin = mix(SKIN, GREEN_SKIN, min(1, lt / 0.6))
    if spec.get("skin"):
        skin = hexc(spec["skin"])

    # Bodenschatten
    if act not in ("fall", "dead") and enter != "drop":
        ctx.save()
        ctx.translate(x, y + 4)
        ctx.scale(s * sc * 1.0, s * sc * 0.22)
        ctx.arc(0, 0, 95, 0, 2 * math.pi)
        ctx.set_source_rgba(0, 0, 0, 0.22)
        ctx.fill()
        ctx.restore()
    ctx.save()
    ctx.translate(x + shake, y + bob)
    ctx.scale(s * sc * face, s * sc)
    ctx.rotate(rot * face)

    # Beine
    for lx in (-30, 30):
        rrect(ctx, lx - 17, -34, 34, 38, 12)
        fs(ctx, mix(trim, (0, 0, 0), 0.35))
    # Arm hinten
    _arm(ctx, (-52, -128), L, body)
    # Körper
    rrect(ctx, -68, -190, 136, 165, 52)
    fs(ctx, body)
    if look.get("stripes"):
        ctx.save()
        rrect(ctx, -68, -190, 136, 165, 52)
        ctx.clip()
        for yy in range(-180, -25, 32):
            ctx.rectangle(-70, yy, 140, 14)
            ctx.set_source_rgba(0.2, 0.2, 0.22, 1)
            ctx.fill()
        ctx.restore()
        rrect(ctx, -68, -190, 136, 165, 52)
        fs(ctx, None)
    # Gürtel / Saum
    ctx.new_path()
    ctx.rectangle(-66, -82, 132, 16)
    fs(ctx, trim, 5)
    # Kopf
    hx, hy, hr = 0, -262, 88
    if look.get("hair"):
        circle(ctx, hx - 10, hy + 20, hr + 6, hexc(look["hair"]))
    circle(ctx, hx, hy, hr, skin)
    if look.get("beard"):
        ctx.new_path()
        ctx.arc(hx, hy + 18, hr - 6, 0.15 * math.pi, 0.85 * math.pi)
        ctx.close_path()
        fs(ctx, hexc(look["beard"]), 6)
    _face(ctx, hx, hy, emo, mouth, lt, seed, has_beard=bool(look.get("beard")))
    if look.get("mustache"):
        ctx.new_path()
        ctx.move_to(hx + 2, hy + 30)
        ctx.curve_to(hx + 30, hy + 18, hx + 55, hy + 34, hx + 62, hy + 46)
        ctx.curve_to(hx + 40, hy + 44, hx + 20, hy + 40, hx + 2, hy + 38)
        ctx.close_path()
        fs(ctx, hexc(look["mustache"]), 4)
    _hat(ctx, look["hat"], hx, hy, hr, body, trim)
    # Arm vorne + gehaltener Gegenstand
    _arm(ctx, (52, -128), R, body)
    held = spec.get("hold")
    if held:
        ctx.save()
        ctx.translate(*R)
        draw_prop_shape(ctx, held, 0.8, lt, held_item=True)
        ctx.restore()
    ctx.restore()

    # Sprechblase / Name
    lab = spec.get("label")
    if lab:
        top = y - 400 * s
        text(ctx, lab, x, top, 46, fill=(1, 1, 1, 1), max_w=420)


def _arm(ctx, shoulder, hand, color):
    line(ctx, shoulder[0], shoulder[1], hand[0], hand[1], OUT, 30)
    line(ctx, shoulder[0], shoulder[1], hand[0], hand[1], color, 17)
    circle(ctx, hand[0], hand[1], 15, SKIN, 6)


def _face(ctx, hx, hy, emo, mouth, lt, seed, has_beard=False):
    ex, ey = 32, -12
    blink = (math.fmod(lt + seed * 0.7, 3.1) < 0.12) and emo not in ("dead",)
    if emo == "dead":
        for sx in (-1, 1):
            cx = hx + sx * ex + 14
            line(ctx, cx - 13, hy + ey - 13, cx + 13, hy + ey + 13, OUT, 7)
            line(ctx, cx - 13, hy + ey + 13, cx + 13, hy + ey - 13, OUT, 7)
    elif emo == "happy":
        for sx in (-1, 1):
            cx = hx + sx * ex + 14
            ctx.new_path()
            ctx.arc(cx, hy + ey + 6, 13, math.pi * 1.1, math.pi * 1.9)
            fs(ctx, None, 7)
    elif emo == "scared":
        for sx in (-1, 1):
            cx = hx + sx * ex + 14
            circle(ctx, cx, hy + ey, 19, (1, 1, 1, 1), 5)
            circle(ctx, cx + 3, hy + ey, 6, OUT, 0)
    elif blink:
        for sx in (-1, 1):
            cx = hx + sx * ex + 14
            line(ctx, cx - 10, hy + ey, cx + 10, hy + ey, OUT, 6)
    else:
        for sx in (-1, 1):
            cx = hx + sx * ex + 14
            circle(ctx, cx, hy + ey, 10 if emo != "sus" else 8, OUT, 0)
            if emo == "sus":
                line(ctx, cx - 17, hy + ey - 9, cx + 17, hy + ey - 9, OUT, 7)
    # Augenbrauen
    brow = {"angry": (14, -10), "scared": (-10, 6), "sick": (-6, 4), "sus": (8, -2), "sad": (-12, 8)}.get(emo)
    if brow:
        for sx in (-1, 1):
            cx = hx + sx * ex + 14
            inner = brow[0] if sx == -1 else brow[0]
            y_in = hy + ey - 32 + (inner if sx == 1 else inner)
            y_out = hy + ey - 32 + brow[1]
            if sx == -1:
                line(ctx, cx - 16, y_out, cx + 14, y_in, OUT, 7)
            else:
                line(ctx, cx - 14, y_in, cx + 16, y_out, OUT, 7)
    # Mund
    mx, my = hx + 18, hy + 38
    if has_beard:
        my -= 4
    if emo == "dead":
        ctx.new_path()
        ctx.move_to(mx - 22, my)
        ctx.line_to(mx + 22, my)
        fs(ctx, None, 6)
        rrect(ctx, mx + 2, my, 16, 20, 7)
        fs(ctx, hexc("#E86A7A"), 5)
    elif mouth > 0.12 or emo == "scared":
        o = max(mouth, 0.55 if emo == "scared" else 0)
        ctx.new_path()
        ctx.save()
        ctx.translate(mx, my + 2)
        ctx.scale(1, 0.35 + 0.65 * o)
        ctx.arc(0, 0, 18, 0, 2 * math.pi)
        ctx.restore()
        fs(ctx, hexc("#5A1E22"), 6)
    elif emo in ("happy", "neutral", "sus"):
        ctx.new_path()
        k = 0.8 if emo == "happy" else 0.45
        ctx.arc(mx, my - 10, 22, math.pi * (0.5 - k / 2), math.pi * (0.5 + k / 2))
        fs(ctx, None, 6)
    elif emo in ("angry", "sad", "sick"):
        ctx.new_path()
        ctx.arc(mx, my + 14, 18, math.pi * 1.25, math.pi * 1.75)
        fs(ctx, None, 6)
        if emo == "sick":
            circle(ctx, hx - 46, hy - 40, 8, hexc("#8FD3FF"), 3)


def _hat(ctx, hat, hx, hy, hr, body, trim):
    top = hy - hr
    if hat == "crown":
        pts = [(-58, top + 18), (-58, top - 42), (-30, top - 12), (0, top - 52), (30, top - 12),
               (58, top - 42), (58, top + 18)]
        poly(ctx, [(hx + a, b) for a, b in pts], hexc("#F2C14E"))
        circle(ctx, hx, top - 6, 8, hexc("#D2384B"), 4)
    elif hat == "tiara":
        poly(ctx, [(hx - 55, top + 22), (hx - 40, top - 70), (hx + 40, top - 70), (hx + 55, top + 22)],
             hexc("#5A3D8C"))
        ctx.new_path()
        ctx.rectangle(hx - 57, top + 4, 114, 20)
        fs(ctx, hexc("#F2C14E"), 5)
    elif hat == "chef":
        circle(ctx, hx - 35, top - 30, 36, (1, 1, 1, 1))
        circle(ctx, hx + 35, top - 30, 36, (1, 1, 1, 1))
        circle(ctx, hx, top - 52, 40, (1, 1, 1, 1))
        rrect(ctx, hx - 58, top - 30, 116, 52, 10)
        fs(ctx, (1, 1, 1, 1))
    elif hat == "hood":
        ctx.new_path()
        ctx.arc(hx, hy, hr + 14, math.pi * 0.95, math.pi * 2.05)
        ctx.line_to(hx + hr + 14, hy + 50)
        ctx.line_to(hx + hr - 4, hy + 50)
        ctx.arc_negative(hx, hy, hr - 4, math.pi * 2.0, math.pi * 1.0)
        ctx.line_to(hx - hr - 14, hy + 50)
        ctx.close_path()
        fs(ctx, body)
    elif hat == "helmet":
        ctx.new_path()
        ctx.arc(hx, hy - 8, hr + 6, math.pi, 2 * math.pi)
        ctx.close_path()
        fs(ctx, hexc("#9AA0A6"))
        ctx.new_path()
        ctx.rectangle(hx - hr - 14, hy - 14, 2 * hr + 28, 16)
        fs(ctx, hexc("#7D838A"), 5)
        poly(ctx, [(hx - 8, top - 6), (hx, top - 40), (hx + 8, top - 6)], trim, 4)
    elif hat == "laurel":
        for sx in (-1, 1):
            for k in range(5):
                a = math.pi * (1.05 + 0.08 * k) if sx == -1 else math.pi * (1.95 - 0.08 * k)
                lx = hx + math.cos(a) * (hr + 2)
                ly = hy + math.sin(a) * (hr + 2)
                ctx.save()
                ctx.translate(lx, ly)
                ctx.rotate(a + math.pi / 2)
                ctx.new_path()
                ctx.scale(1, 0.5)
                ctx.arc(0, 0, 18, 0, 2 * math.pi)
                ctx.restore()
                fs(ctx, hexc("#6FA64A"), 4)
    elif hat == "cap":
        ctx.new_path()
        ctx.arc(hx, hy - 20, hr - 4, math.pi * 1.05, math.pi * 1.95)
        ctx.close_path()
        fs(ctx, trim)
    elif hat == "tophat":
        rrect(ctx, hx - 50, top - 90, 100, 100, 8)
        fs(ctx, hexc("#1E1E1E"))
        rrect(ctx, hx - 78, top + 2, 156, 18, 8)
        fs(ctx, hexc("#1E1E1E"))
    elif hat == "wizard":
        poly(ctx, [(hx - 80, top + 20), (hx + 10, top - 150), (hx + 80, top + 20)], body)
        circle(ctx, hx + 10, top - 150, 10, trim, 4)


# ----------------------------------------------------------------- Requisiten
def draw_prop(ctx, spec: dict, lt: float):
    kind = spec["p"]
    x, y = spec.get("x", 540), spec.get("y", FLOOR)
    s = spec.get("s", 1.0)
    delay = spec.get("delay", 0.0)
    lt -= delay
    if lt < 0:
        return
    anim = spec.get("anim")
    rot = spec.get("rot", 0.0)
    sc = 1.0
    if spec.get("t_end") is not None and lt > spec["t_end"]:
        return
    mv = spec.get("move")
    if mv:
        q = max(0.0, min(1.0, (lt - mv.get("t0", 0.0)) / max(mv.get("dur", 0.6), 0.01)))
        q = q * q * (3 - 2 * q)
        x += (mv["to"][0] - x) * q
        y += (mv["to"][1] - y) * q
    if anim == "pop":
        sc = ease_back(min(1, lt / 0.25))
    elif anim == "drop":
        y -= 1500 * (1 - ease_out(min(1, lt / 0.3)))
    elif anim == "float":
        y += math.sin(lt * 3) * 12
    elif anim == "spin":
        rot += lt * 4
    elif anim == "shake":
        x += math.sin(lt * 50) * 6
    elif anim == "pulse":
        sc = 1 + 0.08 * math.sin(lt * 8)
    if sc <= 0.01:
        return
    ctx.save()
    ctx.translate(x, y)
    ctx.rotate(rot)
    ctx.scale(s * sc, s * sc)
    draw_prop_shape(ctx, kind, 1.0, lt, txt=spec.get("text", ""), glow=spec.get("glow"), spec=spec)
    ctx.restore()


def draw_prop_shape(ctx, kind, s, lt, held_item=False, txt="", glow=None, spec=None):
    ctx.save()
    ctx.scale(s, s)
    if glow:
        g = cairo.RadialGradient(0, -60, 10, 0, -60, 170)
        c = hexc(glow)
        g.add_color_stop_rgba(0, c[0], c[1], c[2], 0.55 + 0.2 * math.sin(lt * 6))
        g.add_color_stop_rgba(1, c[0], c[1], c[2], 0)
        ctx.set_source(g)
        ctx.arc(0, -60, 170, 0, 2 * math.pi)
        ctx.fill()
    if kind == "drumstick":
        ctx.save()
        ctx.rotate(-0.6)
        rrect(ctx, -8, -70, 16, 60, 6)
        fs(ctx, hexc("#F4EBDD"), 5)
        circle(ctx, -9, -72, 10, hexc("#F4EBDD"), 5)
        circle(ctx, 9, -72, 10, hexc("#F4EBDD"), 5)
        ctx.new_path()
        ctx.save()
        ctx.translate(0, 0)
        ctx.scale(1, 1.25)
        ctx.arc(0, 8, 36, 0, 2 * math.pi)
        ctx.restore()
        fs(ctx, hexc("#B5652B"))
        ctx.restore()
    elif kind == "goblet":
        poly(ctx, [(-34, -120), (34, -120), (22, -70), (-22, -70)], hexc("#E2B04A"))
        rrect(ctx, -7, -72, 14, 50, 4)
        fs(ctx, hexc("#E2B04A"), 5)
        rrect(ctx, -30, -26, 60, 14, 6)
        fs(ctx, hexc("#E2B04A"), 5)
        ctx.new_path()
        ctx.rectangle(-30, -118, 60, 12)
        fs(ctx, hexc("#7A1E3A"), 0)
    elif kind == "bottle":
        rrect(ctx, -32, -110, 64, 100, 22)
        fs(ctx, hexc("#8E4CF0"))
        rrect(ctx, -12, -150, 24, 44, 6)
        fs(ctx, hexc("#8E4CF0"))
        rrect(ctx, -15, -166, 30, 20, 5)
        fs(ctx, hexc("#8B5A2B"), 5)
        _skull(ctx, 0, -62, 0.42)
    elif kind == "plate":
        ctx.new_path()
        ctx.save()
        ctx.scale(1, 0.32)
        ctx.arc(0, -40, 120, 0, 2 * math.pi)
        ctx.restore()
        fs(ctx, (0.96, 0.96, 0.96, 1))
        ctx.save()
        ctx.translate(-10, -20)
        draw_prop_shape(ctx, "drumstick", 1.1, lt)
        ctx.restore()
    elif kind == "skull":
        _skull(ctx, 0, -70, 1.0)
    elif kind == "tombstone":
        ctx.new_path()
        ctx.move_to(-110, 0)
        ctx.line_to(-110, -200)
        ctx.arc(0, -200, 110, math.pi, 2 * math.pi)
        ctx.line_to(110, 0)
        ctx.close_path()
        fs(ctx, hexc("#9EA3A8"))
        lines = (txt or "RIP").split("|")
        for i, ln in enumerate(lines):
            text(ctx, ln, 0, -215 + i * 58, 52, fill=hexc("#3A3D40"), stroke=None, max_w=190)
    elif kind == "sword":
        ctx.save()
        ctx.rotate(-0.9)
        poly(ctx, [(-9, -20), (9, -20), (9, -190), (0, -215), (-9, -190)], hexc("#D7DCE0"), 5)
        rrect(ctx, -32, -24, 64, 14, 6)
        fs(ctx, hexc("#8B5A2B"), 5)
        rrect(ctx, -7, -10, 14, 40, 5)
        fs(ctx, hexc("#5A3A1A"), 5)
        ctx.restore()
    elif kind == "knife":
        poly(ctx, [(-6, -10), (6, -10), (6, -80), (0, -95), (-6, -80)], hexc("#D7DCE0"), 5)
        rrect(ctx, -8, -10, 16, 40, 5)
        fs(ctx, hexc("#5A3A1A"), 5)
    elif kind == "horn":
        ctx.save()
        ctx.rotate(-0.5)
        poly(ctx, [(-12, 0), (12, 0), (0, -230)], hexc("#F4EEDC"), 5)
        for k in range(1, 6):
            yy = -k * 36
            w = 12 * (1 - k * 36 / 230)
            line(ctx, -w, yy, w, yy - 10, OUT, 3)
        ctx.restore()
    elif kind == "stone":
        ctx.new_path()
        ctx.save()
        ctx.scale(1, 0.8)
        ctx.arc(0, -60, 55, 0, 2 * math.pi)
        ctx.restore()
        fs(ctx, hexc("#8C7A5E"))
        circle(ctx, -15, -60, 8, hexc("#6E5E46"), 0)
        circle(ctx, 18, -40, 6, hexc("#6E5E46"), 0)
    elif kind == "coins":
        for i, (cx, cy) in enumerate([(-40, -20), (0, -20), (40, -20), (-20, -45), (20, -45), (0, -70)]):
            ctx.new_path()
            ctx.save()
            ctx.translate(cx, cy)
            ctx.scale(1, 0.45)
            ctx.arc(0, 0, 30, 0, 2 * math.pi)
            ctx.restore()
            fs(ctx, hexc("#F2C14E"), 5)
    elif kind == "coin":
        circle(ctx, 0, -30, 26, hexc("#F2C14E"), 5)
        text(ctx, "$", 0, -30, 30, fill=hexc("#B8862B"), stroke=None)
    elif kind == "scroll":
        rrect(ctx, -70, -150, 140, 140, 10)
        fs(ctx, hexc("#EAD9AE"))
        for k in range(4):
            line(ctx, -45, -125 + k * 28, 45, -125 + k * 28, hexc("#8C7A5E"), 5)
    elif kind == "clock":
        circle(ctx, 0, -110, 100, (1, 1, 1, 1), 9)
        for k in range(12):
            a = k / 12 * 2 * math.pi
            line(ctx, math.sin(a) * 80, -110 - math.cos(a) * 80, math.sin(a) * 90, -110 - math.cos(a) * 90, OUT, 5)
        a = lt * 6
        line(ctx, 0, -110, math.sin(a) * 70, -110 - math.cos(a) * 70, OUT, 8)
        line(ctx, 0, -110, math.sin(a / 12) * 45, -110 - math.cos(a / 12) * 45, OUT, 10)
        if txt:
            text(ctx, txt, 0, 40, 64, max_w=500)
    elif kind == "weight":
        poly(ctx, [(-120, 0), (120, 0), (90, -170), (-90, -170)], hexc("#3E4247"))
        rrect(ctx, -30, -210, 60, 50, 18)
        fs(ctx, None)
        text(ctx, txt or "10 TON", 0, -85, 56, fill=(1, 1, 1, 1), stroke=None, max_w=170)
    elif kind == "sign":
        rrect(ctx, -10, -20, 20, 120, 4)
        fs(ctx, hexc("#8B5A2B"), 5)
        w = max(220, text_width(ctx, txt, 60) + 70)
        rrect(ctx, -w / 2, -150, w, 120, 14)
        fs(ctx, hexc("#EAD9AE"))
        text(ctx, txt, 0, -90, 60, fill=OUT, stroke=None)
    elif kind == "question":
        text(ctx, "?", 0, -80, 200, fill=hexc("#F2C14E"), slw=16)
    elif kind == "exclaim":
        text(ctx, "!", 0, -80, 200, fill=hexc("#E23B3B"), slw=16)
    elif kind == "table":
        rrect(ctx, -320, -170, 640, 40, 10)
        fs(ctx, hexc("#8B5A2B"))
        ctx.new_path()
        ctx.rectangle(-320, -145, 640, 60)
        fs(ctx, hexc("#E9E1CF"))
        for lx in (-280, 260):
            ctx.new_path()
            ctx.rectangle(lx, -85, 22, 85)
            fs(ctx, hexc("#6A431F"))
    elif kind == "bars":
        for k in range(-3, 4):
            line(ctx, k * 70, -560, k * 70, 0, hexc("#5F646A"), 22)
            line(ctx, k * 70, -560, k * 70, 0, OUT, 4)
        line(ctx, -230, -540, 230, -540, hexc("#5F646A"), 22)
    elif kind == "narwhal":
        ctx.new_path()
        ctx.save()
        ctx.scale(1, 0.5)
        ctx.arc(0, -90, 150, 0, 2 * math.pi)
        ctx.restore()
        fs(ctx, hexc("#9FB3C8"))
        poly(ctx, [(140, -55), (150, -35), (330, -110)], hexc("#F4EEDC"), 5)
        poly(ctx, [(-140, -45), (-210, -95), (-210, 5)], hexc("#9FB3C8"))
        circle(ctx, 95, -55, 9, OUT, 0)
        for (cx, cy) in [(-40, -70), (-80, -40), (10, -30)]:
            circle(ctx, cx, cy, 9, hexc("#7C8FA3"), 0)
    elif kind == "goat":
        ctx.new_path()
        ctx.save()
        ctx.scale(1, 0.6)
        ctx.arc(0, -160, 110, 0, 2 * math.pi)
        ctx.restore()
        fs(ctx, (0.95, 0.95, 0.93, 1))
        for lx in (-70, -30, 40, 80):
            line(ctx, lx, -60, lx, 0, OUT, 14)
        circle(ctx, 120, -150, 50, (0.95, 0.95, 0.93, 1))
        poly(ctx, [(105, -190), (90, -250), (125, -195)], hexc("#8C7A5E"), 4)
        circle(ctx, 135, -158, 7, OUT, 0)
        poly(ctx, [(120, -110), (128, -70), (138, -110)], (0.95, 0.95, 0.93, 1), 4)
    elif kind == "stopwatch":
        circle(ctx, 0, -150, 140, hexc("#2B2D31"), 10)
        rrect(ctx, -22, -320, 44, 40, 8)
        fs(ctx, hexc("#2B2D31"))
        text(ctx, txt or "60", 0, -150, 130, fill=hexc("#FF4D4D"), stroke=None)
    elif kind == "spark":
        for k in range(8):
            a = k / 8 * 2 * math.pi + lt * 2
            r1, r2 = 50, 95 + 10 * math.sin(lt * 10 + k)
            line(ctx, math.cos(a) * r1, -60 + math.sin(a) * r1, math.cos(a) * r2, -60 + math.sin(a) * r2,
                 hexc("#F2C14E"), 10)
    elif kind == "tape":
        ctx.save()
        ctx.rotate(-0.12)
        ctx.new_path()
        ctx.rectangle(-700, -40, 1400, 80)
        fs(ctx, hexc("#F2D13A"), 6)
        for k in range(-3, 4):
            text(ctx, "CRIME SCENE", k * 420, 0, 46, fill=OUT, stroke=None)
        ctx.restore()
    elif kind == "throne":
        rrect(ctx, -110, -420, 220, 300, 30)
        fs(ctx, hexc("#7A1E2A"))
        rrect(ctx, -140, -160, 280, 70, 16)
        fs(ctx, hexc("#E2B04A"))
        rrect(ctx, -130, -100, 260, 100, 10)
        fs(ctx, hexc("#7A1E2A"))
    else:
        from . import fx
        fx.draw_kind(ctx, kind, lt, txt, glow, spec)
    ctx.restore()


def _skull(ctx, x, y, s):
    ctx.save()
    ctx.translate(x, y)
    ctx.scale(s, s)
    circle(ctx, 0, -10, 52, (0.97, 0.97, 0.95, 1), 6)
    rrect(ctx, -30, 20, 60, 36, 10)
    fs(ctx, (0.97, 0.97, 0.95, 1), 6)
    circle(ctx, -20, -10, 14, OUT, 0)
    circle(ctx, 20, -10, 14, OUT, 0)
    poly(ctx, [(0, 8), (-7, 20), (7, 20)], OUT, 0)
    ctx.restore()


# ----------------------------------------------------------------- Kulissen
def _stone_wall(ctx, base, rows=14, top=0, bottom=FLOOR, seed=1):
    rnd = random.Random(seed)
    ctx.new_path()
    ctx.rectangle(0, top, W, bottom - top)
    ctx.set_source_rgba(*base)
    ctx.fill()
    bh = (bottom - top) / rows
    for r in range(rows):
        off = (r % 2) * 90
        for c in range(-1, 7):
            x = c * 180 + off
            shade = rnd.uniform(-0.04, 0.04)
            col = tuple(max(0, min(1, v + shade)) for v in base[:3]) + (1,)
            rrect(ctx, x + 4, top + r * bh + 4, 172, bh - 8, 8)
            ctx.set_source_rgba(*col)
            ctx.fill()


def _floor(ctx, color, top=FLOOR):
    ctx.new_path()
    ctx.rectangle(0, top, W, H - top)
    fs(ctx, color, 0)
    line(ctx, 0, top, W, top, OUT, 8)


def _sky(ctx, c1, c2, bottom):
    g = cairo.LinearGradient(0, 0, 0, bottom)
    g.add_color_stop_rgba(0, *c1)
    g.add_color_stop_rgba(1, *c2)
    ctx.rectangle(0, 0, W, bottom)
    ctx.set_source(g)
    ctx.fill()


def _banner(ctx, x, color, emblem="#E2B04A"):
    poly(ctx, [(x - 70, 250), (x + 70, 250), (x + 70, 760), (x, 700), (x - 70, 760)], hexc(color))
    circle(ctx, x, 420, 38, hexc(emblem), 6)


def _window(ctx, x, y, w, h, sky="#8FC6E8"):
    ctx.new_path()
    ctx.move_to(x, y + h)
    ctx.line_to(x, y + w / 2)
    ctx.arc(x + w / 2, y + w / 2, w / 2, math.pi, 2 * math.pi)
    ctx.line_to(x + w, y + h)
    ctx.close_path()
    fs(ctx, hexc(sky), 10)
    line(ctx, x + w / 2, y, x + w / 2, y + h, OUT, 8)


def _hills(ctx, color, y, amp, seed):
    rnd = random.Random(seed)
    ctx.new_path()
    ctx.move_to(0, H)
    ctx.line_to(0, y)
    pts = [(i * W / 6, y - rnd.uniform(0, amp)) for i in range(7)]
    for i in range(6):
        x0, y0 = pts[i]
        x1, y1 = pts[i + 1]
        ctx.curve_to(x0 + 90, y0 - 40, x1 - 90, y1 - 40, x1, y1)
    ctx.line_to(W, H)
    ctx.close_path()
    fs(ctx, color, 7)


def draw_set(ctx, name: str, param: str = ""):
    if name == "throne_room":
        _stone_wall(ctx, hexc("#9B4A43"), seed=3)
        _window(ctx, 420, 330, 240, 420)
        _banner(ctx, 170, "#2F4E8C")
        _banner(ctx, 910, "#2F4E8C")
        _floor(ctx, hexc("#6B4A33"))
        ctx.new_path()
        ctx.rectangle(330, FLOOR, 420, H - FLOOR)
        fs(ctx, hexc("#A12C3A"), 6)
    elif name == "banquet":
        _stone_wall(ctx, hexc("#9B4A43"), seed=5)
        _banner(ctx, 140, "#2F4E8C")
        _banner(ctx, 940, "#2F4E8C")
        _window(ctx, 430, 300, 220, 380)
        _floor(ctx, hexc("#6B4A33"))
    elif name == "kitchen":
        ctx.rectangle(0, 0, W, FLOOR)
        ctx.set_source_rgba(*hexc("#D9CBA6"))
        ctx.fill()
        for r in range(0, FLOOR, 90):
            for c in range(0, W, 90):
                rrect(ctx, c + 4, r + 4, 82, 82, 6)
                ctx.set_source_rgba(*hexc("#E8DCC0" if (r // 90 + c // 90) % 2 else "#D4C49E"))
                ctx.fill()
        rrect(ctx, 650, 520, 360, 420, 20)
        fs(ctx, hexc("#5A3A2A"))
        ctx.new_path()
        ctx.arc(830, 820, 110, math.pi, 2 * math.pi)
        ctx.close_path()
        fs(ctx, hexc("#2A1A12"))
        for k in range(3):
            circle(ctx, 780 + k * 50, 790 - (k % 2) * 30, 22, hexc("#F28C28"), 0)
        _floor(ctx, hexc("#8A7A60"))
    elif name == "dungeon":
        _stone_wall(ctx, hexc("#4A4D55"), seed=9)
        _window(ctx, 470, 380, 140, 160, sky="#1B2233")
        _floor(ctx, hexc("#33363C"))
        circle(ctx, 150, 600, 30, hexc("#F28C28"), 6)
    elif name == "battlefield":
        _sky(ctx, hexc("#8CC4E6"), hexc("#D7ECF7"), FLOOR)
        _hills(ctx, hexc("#93B86A"), 1050, 160, 2)
        _hills(ctx, hexc("#7FA650"), 1200, 120, 4)
        _floor(ctx, hexc("#6E9444"))
    elif name == "castle":
        _sky(ctx, hexc("#8CC4E6"), hexc("#D7ECF7"), FLOOR)
        _hills(ctx, hexc("#93B86A"), 1150, 100, 6)
        ctx.new_path()
        ctx.rectangle(240, 620, 600, 720)
        fs(ctx, hexc("#B9B2A6"))
        for tx in (190, 790):
            ctx.new_path()
            ctx.rectangle(tx, 480, 100, 860)
            fs(ctx, hexc("#A8A196"))
            poly(ctx, [(tx - 15, 480), (tx + 50, 360), (tx + 115, 480)], hexc("#2F4E8C"))
        ctx.new_path()
        ctx.move_to(460, FLOOR)
        ctx.line_to(460, 1100)
        ctx.arc(540, 1100, 80, math.pi, 2 * math.pi)
        ctx.line_to(620, FLOOR)
        ctx.close_path()
        fs(ctx, hexc("#3A2A1A"))
        _floor(ctx, hexc("#7FA650"))
    elif name == "graveyard":
        _sky(ctx, hexc("#1C2340"), hexc("#3B3F6B"), FLOOR)
        circle(ctx, 840, 330, 90, hexc("#F3EFC9"), 0)
        _hills(ctx, hexc("#2E3A2E"), 1180, 90, 8)
        _floor(ctx, hexc("#263026"))
    elif name == "roman_hall":
        ctx.rectangle(0, 0, W, FLOOR)
        ctx.set_source_rgba(*hexc("#E9DFC8"))
        ctx.fill()
        for cx in (90, 370, 710, 990):
            ctx.new_path()
            ctx.rectangle(cx - 55, 260, 110, FLOOR - 260)
            fs(ctx, hexc("#F6F1E4"))
            for k in range(1, 4):
                line(ctx, cx - 55 + k * 27, 280, cx - 55 + k * 27, FLOOR - 30, hexc("#CFC6B0"), 5)
            rrect(ctx, cx - 75, 230, 150, 40, 8)
            fs(ctx, hexc("#F6F1E4"))
        ctx.new_path()
        ctx.rectangle(0, 120, W, 110)
        fs(ctx, hexc("#B23A3A"))
        _floor(ctx, hexc("#C9B98F"))
    elif name == "sea":
        _sky(ctx, hexc("#9AD0EE"), hexc("#E1F2FB"), 700)
        g = cairo.LinearGradient(0, 700, 0, H)
        g.add_color_stop_rgba(0, *hexc("#3B7FB8"))
        g.add_color_stop_rgba(1, *hexc("#173A63"))
        ctx.rectangle(0, 700, W, H - 700)
        ctx.set_source(g)
        ctx.fill()
        line(ctx, 0, 700, W, 700, OUT, 8)
        for k in range(8):
            yy = 800 + k * 120
            for c in range(0, W, 220):
                ctx.new_path()
                ctx.arc(c + (k % 2) * 110, yy, 40, math.pi * 1.1, math.pi * 1.9)
                fs(ctx, None, 5, (1, 1, 1, 0.5))
    elif name == "parchment":
        ctx.rectangle(0, 0, W, H)
        ctx.set_source_rgba(*hexc("#E8D8AE"))
        ctx.fill()
        rnd = random.Random(11)
        for _ in range(5):
            cx, cy, r = rnd.uniform(150, 930), rnd.uniform(350, 1350), rnd.uniform(120, 240)
            ctx.new_path()
            for k in range(24):
                a = k / 24 * 2 * math.pi
                rr = r * rnd.uniform(0.75, 1.15)
                p = (cx + math.cos(a) * rr, cy + math.sin(a) * rr)
                (ctx.move_to if k == 0 else ctx.line_to)(*p)
            ctx.close_path()
            fs(ctx, hexc("#C9B27C"), 6)
    elif name in ("burst", "burst_dark", "burst_red", "burst_green"):
        c1, c2 = {
            "burst": ("#F2C14E", "#F7D57E"),
            "burst_dark": ("#2A2C38", "#3A3D4E"),
            "burst_red": ("#B23A3A", "#C9564C"),
            "burst_green": ("#5E8C3A", "#78A84F"),
        }[name]
        ctx.rectangle(0, 0, W, H)
        ctx.set_source_rgba(*hexc(c1))
        ctx.fill()
        cx, cy = W / 2, 900
        for k in range(24):
            if k % 2:
                continue
            a0 = k / 24 * 2 * math.pi
            a1 = (k + 1) / 24 * 2 * math.pi
            ctx.new_path()
            ctx.move_to(cx, cy)
            ctx.line_to(cx + math.cos(a0) * 2400, cy + math.sin(a0) * 2400)
            ctx.line_to(cx + math.cos(a1) * 2400, cy + math.sin(a1) * 2400)
            ctx.close_path()
            ctx.set_source_rgba(*hexc(c2))
            ctx.fill()
    elif name == "void":
        g = cairo.RadialGradient(W / 2, 800, 50, W / 2, 800, 1300)
        g.add_color_stop_rgba(0, 0.16, 0.05, 0.07, 1)
        g.add_color_stop_rgba(1, 0.03, 0.03, 0.04, 1)
        ctx.rectangle(0, 0, W, H)
        ctx.set_source(g)
        ctx.fill()
    elif name == "plain":
        ctx.rectangle(0, 0, W, H)
        ctx.set_source_rgba(*hexc(param or "#2A2C38"))
        ctx.fill()
    else:
        raise KeyError(f"unbekannte Kulisse: {name}")
