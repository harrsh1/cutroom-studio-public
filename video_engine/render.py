import json
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
from backend.app.config import settings
from backend.app.integrations.storage import download
from .media import ff, run, duration

FRONT = Path(__file__).resolve().parents[1] / "frontend"


def overlay(path, text, w, h, layout):
    canvas = Image.new("RGBA", (w, h))
    draw = ImageDraw.Draw(canvas)
    size = int(w * (0.055 if layout == "kinetic" else 0.046))
    font = None
    for name in ("DejaVuSans-Bold.ttf", "arialbd.ttf"):
        try:
            font = ImageFont.truetype(name, size)
            break
        except OSError:
            continue
    if not font:
        font = ImageFont.load_default(size=size)
    lines, line = [], ""
    for word in text.split():
        candidate = (line + " " + word).strip()
        if line and draw.textlength(candidate, font=font) > w * 0.78:
            lines.append(line)
            line = word
        else:
            line = candidate
    lines.append(line)
    y = h * 0.73 - len(lines) * size * 0.60
    for line in lines:
        width = draw.textlength(line, font=font)
        draw.rounded_rectangle(
            ((w - width) / 2 - 7, y - 3, (w + width) / 2 + 7, y + size * 1.18),
            radius=5,
            fill=(12, 15, 20, 210),
        )
        draw.text((w / 2, y), line, font=font, anchor="mt", fill="white")
        y += size * 1.24
    canvas.save(path)


def render_timeline(t, work):
    c = settings()
    clips, voices, props = [], [], []
    for i, scene in enumerate(t.scenes):
        sec = scene.frames / t.fps
        moving = scene.visual["mime"] == "video/mp4"
        asset = download(scene.visual, work / f"scene{i}.{('mp4' if moving else 'png')}")
        voice = download(scene.voice, work / f"voice{i}.wav")
        wav = work / f"track{i}.wav"
        ff(["-i", voice, "-af", f"apad,atrim=duration={sec:.8f}", "-ar", "48000", "-ac", "2", wav])
        voices.append(wav)
        props.append(
            {
                "file": asset.name,
                "moving": moving,
                "sourceFrames": max(1, round(duration(asset) * t.fps)) if moving else scene.frames,
                "frames": scene.frames,
                "caption": scene.narration,
                "transition": scene.transition,
            }
        )
        if c.render_engine == "ffmpeg":
            label = work / f"label{i}.png"
            overlay(label, scene.narration, t.width, t.height, t.layout)
            clip = work / f"clip{i}.mp4"
            filt = f"[0:v]scale={t.width}:{t.height}:force_original_aspect_ratio=increase,crop={t.width}:{t.height},setsar=1,fps={t.fps},eq=saturation=1.04"
            if scene.transition == "fade":
                filt += ",fade=t=in:st=0:d=0.15"
            filt += "[base];[base][1:v]overlay,format=yuv420p"
            ff(
                [
                    *(["-stream_loop", "-1"] if moving else ["-loop", "1", "-framerate", str(t.fps)]),
                    "-i",
                    asset,
                    "-i",
                    label,
                    "-filter_complex",
                    filt,
                    "-an",
                    "-frames:v",
                    str(scene.frames),
                    "-c:v",
                    "libx264",
                    "-threads",
                    "2",
                    "-crf",
                    str(c.crf),
                    clip,
                ]
            )
            clips.append(clip)

    def concat(items, name, suffix):
        playlist = work / (name + ".txt")
        playlist.write_text("".join(f"file '{x.name}'\n" for x in items), encoding="ascii")
        out = work / (name + suffix)
        ff(["-f", "concat", "-safe", "1", "-i", playlist, "-c", "copy", out])
        return out

    speech = concat(voices, "speech", ".wav")
    if c.render_engine == "remotion":
        plan = work / "timeline.json"
        plan.write_text(
            json.dumps(
                {"width": t.width, "height": t.height, "fps": t.fps, "layout": t.layout, "scenes": props}
            ),
            encoding="utf8",
        )
        video = work / "picture.mp4"
        run(["node", FRONT / "render.mjs", plan, video, str(c.crf), c.chrome_binary], FRONT, 900)
    else:
        video = concat(clips, "picture", ".mp4")
    music = download(t.music, work / "music.wav")
    out = work / "master.mp4"
    fx = ["-i", download(t.effects, work / "effects.wav")] if t.effects else []
    mix = "[1:a][bed][3:a]amix=inputs=3" if fx else "[1:a][bed]amix=inputs=2"
    ff(
        [
            "-i",
            video,
            "-i",
            speech,
            "-stream_loop",
            "-1",
            "-i",
            music,
            *fx,
            "-filter_complex",
            "[2:a]volume=0.20[bed];" + mix + ":duration=first:normalize=0,loudnorm=I=-16:TP=-1.5:LRA=9[a]",
            "-map",
            "0:v:0",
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
            "-shortest",
            out,
        ]
    )
    return out
