"""Draw an original animated science plate for each film frame; no stock footage."""

from functools import lru_cache
import json
import math
import subprocess

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from backend.app.config import settings
from video_engine.media import ff
from .brief import W, H, FPS, SCENES, CAPTION, TAGS, WORK, EVID, OUT, directories

NAVY = "#102033"
PANEL = "#13293c"
LINE = "#385166"
LIGHT = "#eff2e5"
DIM = "#aabdc3"
MINT = "#93e0c7"
GOLD = "#ffce66"
CORAL = "#ff917e"


@lru_cache(maxsize=75)
def font(size, style="regular"):
    names = {
        "bold": ["segoeuib.ttf", "DejaVuSans-Bold.ttf"],
        "regular": ["segoeui.ttf", "DejaVuSans.ttf"],
        "mono": ["consola.ttf", "DejaVuSansMono.ttf"],
    }[style]
    for n in names:
        try:
            return ImageFont.truetype(n, size)
        except OSError:
            pass
    raise RuntimeError("Required sans-serif or monospace font is missing")


def txt(d, x, y, s, size=26, fill=LIGHT, style="regular", anchor="lt"):
    d.text((x, y), s, font=font(size, style), fill=fill, anchor=anchor)


def cross(d, x, y, r=9, col=LINE):
    d.line((x - r, y, x + r, y), fill=col, width=2)
    d.line((x, y - r, x, y + r), fill=col, width=2)


def ease(x):
    x = min(1, max(0, x))
    return x * x * (3 - 2 * x)


def arrow(d, x, y, dx, dy, col, w=8):
    a = math.atan2(dy, dx)
    xx = x + dx
    yy = y + dy
    d.line((x, y, xx, yy), col, w)
    d.polygon(
        [
            (xx, yy),
            (xx - 22 * math.cos(a - 0.43), yy - 22 * math.sin(a - 0.43)),
            (xx - 22 * math.cos(a + 0.43), yy - 22 * math.sin(a + 0.43)),
        ],
        fill=col,
    )


@lru_cache(maxsize=1)
def backdrop():
    yy, xx = np.mgrid[0:H, 0:W].astype("float32")
    g = np.exp(-(((xx - 850) / 720) ** 2) - ((yy - 890) / 910) ** 2)
    a = np.stack([11 + 9 * g, 23 + 17 * g, 41 + 18 * g], axis=-1).astype("uint8")
    im = Image.fromarray(a, "RGB")
    d = ImageDraw.Draw(im)
    rng = np.random.default_rng(9011)
    for _ in range(140):
        x = int(rng.uniform(0, W))
        y = int(rng.uniform(0, H))
        d.point((x, y), fill="#5a7786")
    d.rounded_rectangle((78, 583, 986, 1321), radius=36, fill=PANEL, outline="#3e596b", width=2)
    for x in range(118, 960, 45):
        for y in range(663, 1290, 45):
            d.ellipse((x - 1, y - 1, x + 1, y + 1), fill="#415568")
    for x in (107, 957):
        for y in (609, 1293):
            cross(d, x, y, 6)
    return im


@lru_cache(maxsize=2)
def globe(r):
    y, x = np.mgrid[-r : r + 1, -r : r + 1] / r
    z = np.sqrt(np.maximum(0, 1 - x * x - y * y))
    latitude = np.arcsin(np.clip(-y, -1, 1))
    lon = np.arctan2(x, np.maximum(z, 0.001))
    lighting = np.clip(-0.48 * x - 0.42 * y + 0.71 * z, -0.15, 1)
    sea = np.stack([28 + 38 * lighting, 74 + 98 * lighting, 92 + 82 * lighting], axis=-1)
    grid = (abs(np.sin(6 * latitude)) < 0.029) | (abs(np.sin(6 * (lon + 0.17))) < 0.028)
    sea[grid] = sea[grid] * 0.67 + np.array([174, 227, 205]) * 0.33
    edge = (x * x + y * y > 0.963) & (x * x + y * y <= 1)
    sea[edge] = sea[edge] * 0.45 + np.array([163, 234, 216]) * 0.55
    return Image.fromarray(
        np.dstack((sea.clip(0, 255).astype("uint8"), np.uint8(x * x + y * y <= 1) * 255)), "RGBA"
    )


def pencil(d, cx, cy, length, deg):
    a = math.radians(deg)
    co, si = math.cos(a), math.sin(a)

    def tr(x, y):
        return cx + length * (x * co - y * si), cy + length * (x * si + y * co)

    def poly(coords, color):
        d.polygon([tr(x, y) for x, y in coords], fill=color)

    def rect(a, b, h, col):
        poly([(a, -h), (b, -h), (b, h), (a, h)], col)

    rect(-0.48, 0.34, 0.063, "#f5b14b")
    poly([(-0.48, -0.063), (0.34, -0.063), (0.34, -0.022), (-0.48, -0.022)], "#ffe2a0")
    poly([(-0.48, 0.025), (0.34, 0.025), (0.34, 0.063), (-0.48, 0.063)], "#b66a31")
    rect(-0.53, -0.45, 0.062, CORAL)
    rect(-0.46, -0.388, 0.067, "#bccbc7")
    for i in (-0.452, -0.432, -0.411):
        rect(i, i + 0.005, 0.064, "#708e94")
    poly([(0.34, -0.063), (0.515, 0), (0.34, 0.063)], "#efd2a2")
    poly([(0.455, -0.022), (0.52, 0), (0.455, 0.022)], "#253043")


def cabin(im, d, t, p, ending):
    # A cutaway window and floor define the observer's frame without borrowed footage.
    window = [
        (180, 792),
        (240, 735),
        (796, 735),
        (863, 795),
        (863, 1048),
        (803, 1108),
        (243, 1108),
        (180, 1048),
    ]
    d.polygon(window, fill="#213c50", outline="#79949c", width=4)
    inner = [
        (199, 799),
        (248, 757),
        (789, 757),
        (839, 801),
        (839, 1038),
        (790, 1082),
        (252, 1082),
        (199, 1038),
    ]
    d.polygon(inner, fill="#0d1d31", outline="#587385", width=3)
    for j in range(26):
        x = 258 + (j * 137) % 517
        y = 781 + (j * 83) % 226
        d.ellipse((x, y, x + 2 + j % 2, y + 2 + j % 2), fill="#9fb5bc")
    horizon = Image.new("RGB", (W, H), "#0d1d31")
    hd = ImageDraw.Draw(horizon)
    for off, col, w in [(0, "#456d81", 4), (7, "#92d1c8", 5), (16, "#436a77", 8), (30, "#2d4a61", 11)]:
        hd.arc((-45, 1022 + off, 1037, 1787 + off), 225, 313, fill=col, width=w)
    # Paint only the lit arc pixels inside the window, never across the cabin wall.
    box = (200, 975, 840, 1084)
    region = horizon.crop(box)
    from PIL import ImageChops

    visible = (
        ImageChops.difference(region, Image.new("RGB", region.size, "#0d1d31"))
        .convert("L")
        .point(lambda x: 255 if x else 0)
    )
    mask = Image.new("L", region.size, 0)
    ImageDraw.Draw(mask).polygon([(x - box[0], y - box[1]) for x, y in inner], fill=255)
    im.paste(region, box, ImageChops.multiply(mask, visible))
    for x in (217, 822):
        for y in (789, 1057):
            d.ellipse((x - 4, y - 4, x + 4, y + 4), fill="#8aa7ac")
    d.line((160, 1195, 877, 1195), fill="#84a3a8", width=4)
    for x in range(162, 877, 35):
        d.line((x, 1197, x - 14, 1211), fill="#57717e", width=3)
    txt(d, 160, 1228, "CABIN FLOOR", 22, DIM, "mono")
    cy = 935 + 6 * math.sin(t * 0.86)
    if ending:
        d.line((832, cy, 832, 1194), MINT, 2)
        for y in (cy, 1194):
            d.line((820, y, 844, y), MINT, 3)
        txt(d, 640, 1228, "SHARED FREE FALL", 22, MINT, "mono")
    pencil(d, 526 + 6 * math.sin(t * 0.55), cy, 415, -12 + 2.8 * math.sin(t * 0.53))
    d.line((325, 854, 359, 817, 431, 817), fill=DIM, width=2)
    txt(d, 322, 786, "01  /  PENCIL", 19, MINT, "mono")


def chart(d, t, p):
    txt(d, 158, 722, "GRAVITATIONAL PULL", 28, MINT, "mono")
    rows = [("EARTH’S SURFACE", 100, LIGHT), ("AT THE STATION", 90, GOLD)]
    for n, (label, val, col) in enumerate(rows):
        y = 831 + 166 * n
        txt(d, 158, y, label, 26, DIM, "mono")
        txt(d, 895, y + 3, "100%" if n == 0 else "≈90%", 40, col, "bold", "rt")
        d.rounded_rectangle((158, y + 68, 895, y + 101), radius=12, fill="#2e4556")
        right = 158 + 737 * (val / 100)
        d.rounded_rectangle((158, y + 68, right, y + 101), radius=12, fill=col)
        point = 159 + (right - 160) * ((t * 0.24 + 0.5 * n) % 1)
        d.line((point, y + 73, point, y + 96), fill="#697d78" if n == 0 else "#ae812c", width=3)
        for k in range(11):
            x = 158 + k * 73.7
            d.line((x, y + 107, x, y + 114), fill="#70838b", width=2)
    txt(d, 158, 1224, "SURFACE STRENGTH = 100%   •   SOURCE: NASA", 23, DIM, "mono")


def falling(d, t, p):
    cy = 844 + 204 * ease(p)
    for j in range(9):
        y = 735 + j * 53
        d.line((175, y, 205 + (j % 2) * 14, y), fill="#526c79", width=3)
    txt(d, 178, 686, "EARTH-RELATIVE POSITION", 21, DIM, "mono")
    left, right = 278, 750
    d.rounded_rectangle(
        (left, cy - 72, right, cy + 72), radius=65, fill="#3c5965", outline="#a4b9b9", width=4
    )
    d.rounded_rectangle(
        (left + 30, cy - 49, right - 32, cy + 49), radius=39, fill="#122b3c", outline="#69848c", width=3
    )
    pencil(d, 509, cy - 1, 192, -8)
    for dx in (0, 420):
        arrow(d, 309 + dx, cy + 90, 0, 69, CORAL, 6)
    txt(d, 158, 1226, "STATION + PENCIL", 24, LIGHT, "mono")
    txt(d, 896, 1226, "TOWARD EARTH  ↓", 23, CORAL, "mono", "rt")


def orbit(im, d, t, p):
    cx, cy, r, orb = 506, 961, 142, 225
    d.ellipse((cx - orb, cy - orb, cx + orb, cy + orb), outline="#4d6978", width=3)
    angle = -1.65 + 1.58 * ease(p)
    trail = [
        (cx + orb * math.cos(angle - 0.7 + i * 0.7 / 60), cy + orb * math.sin(angle - 0.7 + i * 0.7 / 60))
        for i in range(61)
    ]
    d.line(trail, fill=MINT, width=5)
    planet = globe(r)
    im.paste(planet, (cx - r, cy - r), planet)
    txt(d, cx, cy + 3, "EARTH", 24, LIGHT, "mono", "mm")
    x, y = cx + orb * math.cos(angle), cy + orb * math.sin(angle)
    tx, ty = -math.sin(angle), math.cos(angle)
    arrow(d, x, y, 110 * tx, 110 * ty, GOLD)
    arrow(d, x, y, -72 * math.cos(angle), -72 * math.sin(angle), CORAL)
    for side in (-1, 1):
        sx = x + side * 23
        d.rectangle((sx - 10, y - 9, sx + 10, y + 9), fill="#5f8ea0", outline="#c5d7d4", width=2)
        d.line((sx, y - 9, sx, y + 9), fill="#b3d8de", width=2)
    d.rounded_rectangle((x - 12, y - 8, x + 12, y + 8), radius=4, fill=LIGHT)
    d.ellipse((158, 1234, 171, 1247), fill=CORAL)
    txt(d, 184, 1229, "GRAVITY", 23, LIGHT, "mono")
    d.ellipse((465, 1234, 478, 1247), fill=GOLD)
    txt(d, 491, 1229, "SIDEWAYS MOTION", 23, LIGHT, "mono")


def wrap(d, text, size, limit):
    rows = []
    line = ""
    for word in text.split():
        candidate = (line + " " + word).strip()
        if line and d.textlength(candidate, font=font(size, "regular")) > limit:
            rows.append(line)
            line = word
        else:
            line = candidate
    if line:
        rows.append(line)
    return rows


def frame(idx, sc, f, total):
    t = f / FPS
    p = (f - sc["first_frame"]) / max(1, sc["end_frame"] - sc["first_frame"] - 1)
    im = backdrop().copy()
    d = ImageDraw.Draw(im)
    d.arc((94, 156, 146, 200), -30, 294, fill=MINT, width=4)
    d.ellipse((111, 169, 130, 188), outline=GOLD, width=3)
    txt(d, 165, 164, "FIELD NOTES", 34, LIGHT, "bold")
    txt(d, 946, 174, "SPACE SCIENCE    /    001", 22, DIM, "mono", "rt")
    d.line((95, 231, 950, 231), fill=LINE, width=2)
    for j, line in enumerate(SCENES[idx]["head"]):
        size = 95
        while d.textlength(line, font=font(size, "bold")) > 857:
            size -= 1
        txt(d, 92, 279 + j * 116, line, size, LIGHT if j == 0 else MINT, "bold")
    txt(d, 111, 625, SCENES[idx]["plate"], 23, MINT, "mono")
    txt(d, 947, 627, "SCHEMATIC", 20, DIM, "mono", "rt")
    if idx in (0, 4):
        cabin(im, d, t, p, idx == 4)
    elif idx == 1:
        chart(d, t, p)
    elif idx == 2:
        falling(d, t, p)
    else:
        orbit(im, d, t, p)
    cue = next((q for q in sc["cues"] if q["start"] - 1e-4 <= t < q["end"]), None)
    if cue:
        rows = wrap(d, cue["text"], 46, 808)
        y = 1456 - (len(rows) - 1) * 28
        d.line((97, y - 2, 97, y + len(rows) * 57 - 12), fill=GOLD, width=5)
        for n, line in enumerate(rows):
            txt(d, 123, y + n * 57, line, 46, LIGHT)
    for i in range(5):
        x = 98 + i * 170
        d.rounded_rectangle((x, 1669, x + 150, 1674), radius=3, fill="#30465a")
        if i < idx or (i == idx and p > 0.015):
            d.rounded_rectangle((x, 1669, x + 150 * (1 if i < idx else p), 1674), radius=3, fill=MINT)
    txt(d, 96, 1701, "ORBITAL MECHANICS", 20, DIM, "mono")
    txt(d, 946, 1701, f"PLATE {idx + 1:02d} / 05", 20, DIM, "mono", "rt")
    return im


def main():
    directories()
    timeline = json.loads((EVID / "timeline.json").read_text(encoding="utf8"))
    if not (EVID / "research.json").is_file():
        raise RuntimeError("Verify research first")
    cfg = settings()
    frames = timeline[-1]["end_frame"]
    picture = WORK / "picture.mp4"
    args = [
        cfg.ffmpeg,
        "-hide_banner",
        "-v",
        "error",
        "-y",
        "-f",
        "rawvideo",
        "-pix_fmt",
        "rgb24",
        "-s",
        f"{W}x{H}",
        "-r",
        str(FPS),
        "-i",
        "pipe:0",
        "-an",
        "-c:v",
        "libx264",
        "-preset",
        "veryfast",
        "-crf",
        "18",
        "-threads",
        "3",
        "-pix_fmt",
        "yuv420p",
        "-g",
        "60",
        "-x264-params",
        "open-gop=0",
        "-color_primaries",
        "bt709",
        "-colorspace",
        "bt709",
        "-color_trc",
        "bt709",
        str(picture),
    ]
    with subprocess.Popen(args, stdin=subprocess.PIPE) as writer:
        for i, sc in enumerate(timeline):
            for f in range(sc["first_frame"], sc["end_frame"]):
                writer.stdin.write(frame(i, sc, f, frames).tobytes())
        writer.stdin.close()
        if writer.wait():
            raise RuntimeError("Picture encoding failed")
    candidate = WORK / "candidate.mp4"
    ff(
        [
            "-i",
            picture,
            "-i",
            WORK / "narration.wav",
            "-i",
            WORK / "bed.wav",
            "-filter_complex",
            "[1:a][2:a]amix=inputs=2:duration=first:normalize=0,loudnorm=I=-16:TP=-1.5:LRA=9[a]",
            "-map",
            "0:v",
            "-map",
            "[a]",
            "-c:v",
            "copy",
            "-c:a",
            "aac",
            "-ar",
            "48000",
            "-ac",
            "2",
            "-b:a",
            "128k",
            "-movflags",
            "+faststart",
            "-use_editlist",
            "0",
            "-metadata",
            "title=Falling Together | Field Notes",
            candidate,
        ]
    )
    (OUT / "caption.txt").write_text(CAPTION + "\n\n" + " ".join(TAGS) + "\n", encoding="utf8")
    print("Candidate encoded:", frames, "frames;", candidate)


if __name__ == "__main__":
    main()
