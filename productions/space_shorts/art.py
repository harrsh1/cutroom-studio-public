"""Original full-bleed motion graphics, with one visual language per episode."""

from functools import lru_cache
import math

import numpy as np
from PIL import Image, ImageDraw
from productions.falling_together.render import font, txt, wrap, ease, arrow, globe
from .episodes import EPISODES

W, H, FPS = 1080, 1920, 30
WHITE = "#fff9ef"
ACCENT = {"mars-blue-hour": "#a8e5fc", "moon-chair-test": "#e1c7ff", "venus-clock-race": "#ffdb80"}


def circ(d, x, y, r, fill=None, outline=None, width=1):
    d.ellipse((x - r, y - r, x + r, y + r), fill=fill, outline=outline, width=width)


def gradient(stops):
    ys = np.arange(H)
    col = np.stack([np.interp(ys, [p for p, _ in stops], [c[k] for _, c in stops]) for k in range(3)], 1)
    return np.broadcast_to(col[:, None, :], (H, W, 3)).copy().astype("float32")


@lru_cache(maxsize=18)
def background(slug, i):
    if slug == "mars-blue-hour":
        stops = [
            (0, (24, 24, 39)),
            (530, (67, 39, 46)),
            (900, (185, 102, 69)),
            (1170, (237, 163, 107)),
            (1450, (51, 32, 34)),
            (1919, (18, 24, 34)),
        ]
        a = gradient(stops)
        y, x = np.ogrid[:H, :W]
        core = np.exp(-(((x - 657) / 144) ** 2 + ((y - 942) / 92) ** 2) * 0.55)
        sky = np.array([141, 203, 234], dtype="float32") if i != 0 else np.array([171, 162, 151])
        mix = (core * (0.96 if i in (1, 4) else 0.35))[:, :, None]
        a = a * (1 - mix) + sky * mix
        if i == 0:
            l = a[:, :, 0] * 0.30 + a[:, :, 1] * 0.59 + a[:, :, 2] * 0.11
            a = a * 0.22 + l[:, :, None] * 0.78
    else:
        moon = slug == "moon-chair-test"
        stops = (
            [(0, (12, 15, 33)), (760, (30, 35, 73)), (1190, (41, 39, 79)), (1919, (13, 16, 31))]
            if moon
            else [
                (0, (20, 22, 24)),
                (550, (36, 30, 29)),
                (945, (67, 45, 32)),
                (1350, (36, 29, 27)),
                (1919, (17, 20, 22)),
            ]
        )
        a = gradient(stops)
        y, x = np.ogrid[:H, :W]
        g = np.exp(-(((x - (275 if moon else 761)) / 490) ** 2 + ((y - 943) / 470) ** 2))
        a += g[:, :, None] * np.array([9, 7, 25] if moon else [21, 13, 4])
    rng = np.random.default_rng(49 + i)
    a += rng.normal(0, 0.75, (H, W, 1)).astype("float32")
    im = Image.fromarray(a.clip(0, 255).astype("uint8"))
    d = ImageDraw.Draw(im)
    if slug != "mars-blue-hour":
        rng = np.random.default_rng(10)
        for _ in range(235 if slug == "moon-chair-test" else 72):
            px = int(rng.uniform(0, W))
            py = int(rng.uniform(100, 1450))
            r = float(rng.uniform(0.4, 1.8))
            circ(d, px, py, r, fill="#72738b" if slug == "moon-chair-test" else "#7c6850")
    return im


@lru_cache(maxsize=8)
def orb_image(kind, r):
    y, x = np.mgrid[-r : r + 1, -r : r + 1] / r
    data = np.maximum(0, 1 - x * x - y * y)
    z = np.sqrt(data)
    lat = np.arcsin(np.clip(-y, -1, 1))
    lon = np.arctan2(x, np.maximum(0.001, z))
    light = np.maximum(0, -0.48 * x - 0.51 * y + 0.66 * z)
    if kind == "venus":
        waves = np.sin(14 * lat + 1.3 * np.sin(lon * 3 + lat * 4)) + 0.45 * np.sin(
            31 * lat + 3 * np.sin(lon * 2 + lat)
        )
        channels = [76 + 170 * light + 8 * waves, 45 + 139 * light + 14 * waves, 33 + 83 * light + 11 * waves]
    else:
        rock = np.sin(lon * 6 + lat * 5) * np.cos(lat * 7) + 0.35 * np.sin(21 * lon + lat * 22)
        channels = [75 + 140 * light + 9 * rock, 69 + 137 * light + 8 * rock, 90 + 143 * light + 10 * rock]
    rgb = np.stack(channels, -1).clip(0, 255).astype("uint8")
    mask = np.uint8(data > 0) * 255
    im = Image.fromarray(np.dstack([rgb, mask]), "RGBA")
    if kind == "moon":
        # Surface details and the golden marker rotate together.
        dr = ImageDraw.Draw(im)
        rng = np.random.default_rng(520)
        for _ in range(82):
            xx, yy = rng.uniform(-0.93, 0.93, 2)
            cr = rng.uniform(0.016, 0.091) * r
            if xx * xx + yy * yy > (0.95 - cr / r) ** 2:
                continue
            px, py = int(r + xx * r), int(r + yy * r)
            surface = rgb[py, px].astype(float)
            dr.ellipse(
                (px - cr, py - cr * 0.81, px + cr, py + cr * 0.81),
                fill=tuple(int(v) for v in surface * 0.78) + (255,),
            )
            dr.arc(
                (px - cr, py - cr * 0.81, px + cr, py + cr * 0.81),
                10,
                145,
                fill=tuple(int(v) for v in np.minimum(surface * 1.10, 255)) + (255,),
                width=max(1, r // 85),
            )
        px, py = r * 0.46, r
        circ(dr, px, py, max(17, r * 0.12), fill="#211c35", outline="#ffe083", width=max(2, r // 60))
        circ(dr, px, py, max(12, r * 0.075), fill="#ffdc65")
    return im


def paste(im, sprite, cx, cy):
    im.paste(sprite, (round(cx - sprite.width / 2), round(cy - sprite.height / 2)), sprite)


def small_label(d, x, y, s, c=WHITE, size=24):
    txt(d, x, y, s, size, c, "mono")


def mars(im, d, i, p, t):
    # Horizon bands are different depths: parallax remains even on the hold beats.
    if i in (0, 1, 4):
        cx, cy = 657, 928 + 12 * ease(p)
        circ(d, cx, cy, 33, fill="#fff0cf" if i == 0 else "#e4f3fa")
        for level, (base, amp, col) in enumerate(
            [(1060, 62, "#9c6254"), (1140, 54, "#75483f"), (1222, 68, "#4d3434"), (1330, 34, "#30282c")]
        ):
            points = []
            for x in range(-16, W + 32, 12):
                u = x / 198 + level * 0.71 + t * 0.012 * (1 + level)
                points.append(
                    (
                        x,
                        base
                        + amp
                        * (0.58 * math.sin(u) + 0.26 * math.cos(1.8 * u) + 0.22 * math.sin(3.1 * u + 0.2)),
                    )
                )
            d.polygon([(-16, H), *points, (W + 32, H)], fill=col)
            d.line(points, fill=["#ae7962", "#885445", "#61403c", "#483539"][level], width=3)
        if i == 0:
            for j, (x, c, s) in enumerate([(120, "#df9855", "A  /  ORANGE"), (581, "#87caea", "B  /  BLUE")]):
                d.rounded_rectangle(
                    (x, 682, x + 357, 760), radius=34, fill="#352d31", outline="#a19490", width=2
                )
                circ(d, x + 40, 721, 15, fill=c)
                small_label(d, x + 69, 709, s, size=26)
        else:
            for a in range(4):
                d.arc((cx - 92, cy - 92, cx + 92, cy + 92), a * 90 + 10, a * 90 + 50, fill="#c0dfed", width=3)
            d.line((cx - 91, cy, cx - 160, cy - 85, cx - 301, cy - 85), fill="#f2eff0", width=2)
            small_label(d, cx - 299, cy - 122, "BLUE HALO", size=23)
    else:
        # Illustrative directional scatter: blue clustered near forward direction, warm light at wider angles.
        d.rounded_rectangle((76, 697, 989, 1261), radius=38, fill="#302c37", outline="#9a7770", width=2)
        small_label(d, 119, 747, "DIRECTION OF SCATTER", ACCENT["mars-blue-hour"])
        sx, sy = 474, 994
        for j in range(4):
            yy = sy - 23 + j * 15
            d.line((135, yy, sx - 22, yy), fill="#d3c8bd", width=3)
            dot = 142 + ((t * 0.55 + j * 0.2) % 1) * 286
            circ(d, dot, yy, 4, fill=WHITE)
        for j, angle in enumerate([-0.83, -0.50, -0.13, -0.025, 0.075, 0.46, 0.79]):
            col = "#92d8fc" if j in (2, 3, 4) else ("#e78b64" if j % 2 else "#e3b66a")
            dx, dy = 337 * math.cos(angle), 242 * math.sin(angle)
            d.line(
                (sx, sy, sx + dx, sy + dy),
                fill=col,
                width=4 if (i == 3 and j not in (2, 3, 4)) or (i == 2 and j in (2, 3, 4)) else 2,
            )
            u = (t * 0.44 + j * 0.12) % 1
            circ(d, sx + u * dx, sy + u * dy, 6, fill=col)
        for j in range(17):
            px = sx + 21 * math.cos(j * 2.4) * math.sqrt(j / 17)
            py = sy + 30 * math.sin(j * 2.4) * math.sqrt(j / 17)
            circ(d, px, py, 8, fill="#caa88a", outline="#6a5050")
        small_label(d, 134, 1180, "SUNLIGHT", size=22)
        small_label(d, 423, 1180, "DUST", size=22)
        small_label(d, 680, 1180, "OUTGOING LIGHT", size=22)


def moon(im, d, i, p, t):
    gold = "#ffdc65"
    lav = "#c9b6ff"
    if i == 0:
        paste(im, globe(76), 196, 995)
        paste(im, orb_image("moon", 218), 655, 965 + 5 * math.sin(t))
        d.line((295, 991, 437, 965), fill="#98899f", width=3)
        small_label(d, 132, 1104, "EARTH", size=23)
        d.line((523, 958, 453, 819, 324, 819), fill=gold, width=3)
        small_label(d, 324, 775, "WATCH THIS DOT", gold)
    elif i == 4:
        cx, cy, r = 526, 998, 187
        circ(d, cx, cy, r, outline="#9280af", width=3)
        # Top-down seat, backrest, and an orbiting figure oriented toward the seat.
        d.rounded_rectangle(
            (cx - 58, cy - 63, cx + 58, cy + 55), radius=20, fill="#a68ac1", outline="#eddbf9", width=4
        )
        d.rounded_rectangle((cx - 65, cy - 71, cx + 65, cy - 48), radius=7, fill="#dac8e5")
        txt(d, cx, cy + 2, "SEAT", 22, "#281d33", "bold", "mm")
        a = -math.tau * ease(p)
        x = cx + r * math.cos(a)
        y = cy + r * math.sin(a)
        tangent = (-math.sin(a), math.cos(a))
        d.line(
            (x - 31 * tangent[0], y - 31 * tangent[1], x + 31 * tangent[0], y + 31 * tangent[1]),
            fill=gold,
            width=20,
        )
        circ(d, x, y, 23, fill="#fff0c6", outline="#382945", width=3)
        txt(d, x, y + 50, "YOU", 21, gold, "mono", "mm")
        arrow(d, x - 31 * math.cos(a), y - 31 * math.sin(a), -42 * math.cos(a), -42 * math.sin(a), gold, 5)
        small_label(d, 133, 1266, "WALK A LAP  /  KEEP FACING THE SEAT", gold, 23)
    else:
        cx, cy, r = 517, 973, 234
        turns = [0, 0.0, 0.45, 0.5][i] + [0, 0.45, 0.05, 0.5][i] * ease(p)
        a = -math.tau * turns
        circ(d, cx, cy, r, outline="#655781", width=3)
        for j in range(48):
            q = math.tau * j / 48
            d.line(
                (
                    cx + (r + 6) * math.cos(q),
                    cy + (r + 6) * math.sin(q),
                    cx + (r + 14) * math.cos(q),
                    cy + (r + 14) * math.sin(q),
                ),
                fill="#5e5a79",
                width=2,
            )
        trail = [
            (cx + r * math.cos(-math.tau * turns * j / 100), cy + r * math.sin(-math.tau * turns * j / 100))
            for j in range(101)
        ]
        d.line(trail, fill=lav, width=5)
        paste(im, globe(78), cx, cy)
        x, y = cx + r * math.cos(a), cy + r * math.sin(a)
        for j in range(9):
            r1 = 86 + j * 10
            d.line(
                (
                    cx + r1 * math.cos(a),
                    cy + r1 * math.sin(a),
                    cx + (r1 + 4) * math.cos(a),
                    cy + (r1 + 4) * math.sin(a),
                ),
                fill=gold,
                width=2,
            )
        paste(im, orb_image("moon", 80).rotate(-math.degrees(a), Image.Resampling.BICUBIC), x, y)
        small_label(d, 135, 1266, f"LAP  /  {round(100 * turns):02d}% ", lav)
        small_label(d, 596, 1266, "GOLD = NEAR SIDE", gold, 22)


def dial(d, cx, cy, r, portion, col, label, reverse=False):
    circ(d, cx, cy, r, fill="#1e2227", outline="#73624f", width=3)
    for j in range(48):
        a = math.tau * j / 48
        rad = 12 if j % 4 == 0 else 6
        d.line(
            (
                cx + (r - 11) * math.cos(a),
                cy + (r - 11) * math.sin(a),
                cx + (r - 11 - rad) * math.cos(a),
                cy + (r - 11 - rad) * math.sin(a),
            ),
            fill="#887a63",
            width=2,
        )
    frac = min(1, max(0, portion))
    pts = [
        (
            cx + (r - 29) * math.cos(-math.pi / 2 + (1 if reverse else -1) * math.tau * frac * n / 110),
            cy + (r - 29) * math.sin(-math.pi / 2 + (1 if reverse else -1) * math.tau * frac * n / 110),
        )
        for n in range(111)
    ]
    d.line(pts, fill=col, width=9)
    tx, ty = pts[-1]
    circ(d, tx, ty, 8, fill=col)
    txt(d, cx, cy - 12, f"{round(100 * frac)}%", 56, WHITE, "bold", "mm")
    txt(d, cx, cy + 56, label, 24, col, "mono", "mm")


def venus(im, d, i, p, t):
    gold = "#ffd778"
    mint = "#84d9c0"
    if i == 0:
        cx, cy = 552, 943
        paste(im, orb_image("venus", 202), cx, cy)
        for j, (r, col) in enumerate([(246, gold), (266, mint)]):
            a = (-68 + t * 12 * (1 if j else -1)) % 360
            d.arc((cx - r, cy - r, cx + r, cy + r), a, a + 275, fill=col, width=4)
        small_label(d, 157, 1272, "01 / ORBIT", gold)
        small_label(d, 635, 1272, "02 / SPIN", mint)
    elif i == 4:
        for j, (n, label, col) in enumerate([("225", "ONE ORBIT", gold), ("243", "ONE SPIN", mint)]):
            y = 810 + 220 * j
            d.line((122, y - 32, 941, y - 32), fill="#8a7558", width=2)
            txt(d, 123, y, n, 132, col, "bold")
            small_label(d, 522, y + 43, label, WHITE, 31)
            small_label(d, 522, y + 99, "EARTH DAYS", col, 22)
    else:
        day = [0, 0, 110, 225][i] + [0, 110, 115, 18][i] * ease(p)
        txt(d, 533, 758, f"DAY {round(day):03d}", 48, WHITE, "mono", "mm")
        dial(d, 320, 1000, 163, day / 225, gold, "ORBIT")
        dial(d, 753, 1000, 163, day / 243, mint, "SPIN", True)
        d.line((120, 1230, 947, 1230), fill="#8f795c", width=2)
        small_label(d, 125, 1264, "TIME BASE  /  EARTH DAYS", gold, 24)


def frame(slug, idx, sc, f):
    e = EPISODES[slug]
    p = (f - sc["first_frame"]) / max(1, sc["end_frame"] - sc["first_frame"] - 1)
    t = f / FPS
    im = background(slug, idx).copy()
    d = ImageDraw.Draw(im)
    accent = ACCENT[slug]
    d.line((98, 177, 157, 177), fill=accent, width=6)
    small_label(d, 185, 158, e["series"], WHITE, 31)
    small_label(
        d,
        98,
        244,
        ["COLOR STUDY", "TRACK THE MARKER", "PLANETARY CHRONOGRAPH"][list(EPISODES).index(slug)],
        accent,
        24,
    )
    for j, line in enumerate(e["scenes"][idx]["head"]):
        size = 124 if slug != "venus-clock-race" else 132
        while d.textlength(line, font=font(size, "bold")) > 863:
            size -= 1
        txt(d, 89, 302 + 144 * j, line, size, WHITE if not j else accent, "bold")
    if slug == "mars-blue-hour":
        mars(im, d, idx, p, t)
    elif slug == "moon-chair-test":
        moon(im, d, idx, p, t)
    else:
        venus(im, d, idx, p, t)
    # Subtitles always sit on an opaque, high-contrast surface clear of UI rails.
    cue = next((c for c in sc["cues"] if c["start"] - 0.0001 <= t < c["end"]), None)
    if cue:
        lines = wrap(d, cue["text"], 47, 806)
        height = 32 + 57 * len(lines)
        top = 1474 - height // 2
        d.rounded_rectangle((80, top, 964, top + height), radius=22, fill="#111b29")
        for n, line in enumerate(lines):
            txt(d, 113, top + 15 + n * 57, line, 47, WHITE)
    for n in range(5):
        x = 97 + n * 173
        d.rounded_rectangle((x, 1641, x + 155, 1646), radius=2, fill="#5a5357")
        if n < idx or (n == idx and p > 0.02):
            d.rounded_rectangle((x, 1641, x + 155 * (1 if n < idx else p), 1646), radius=2, fill=accent)
    small_label(
        d,
        97,
        1681,
        "ORIGINAL ILLUSTRATION" if slug == "mars-blue-hour" else "SCHEMATIC  /  NOT TO SCALE",
        WHITE,
        20,
    )
    txt(d, 944, 1680, f"0{idx + 1} / 05", 22, accent, "mono", "rt")
    return im
