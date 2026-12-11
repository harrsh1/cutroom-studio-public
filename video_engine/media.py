import json
import re
import subprocess
from pathlib import Path
from backend.app.config import settings


def run(args, cwd=None, timeout=240):
    try:
        result = subprocess.run(
            list(map(str, args)),
            cwd=cwd,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=timeout,
            shell=False,
        )
    except (subprocess.TimeoutExpired, FileNotFoundError):
        raise RuntimeError("Media tool unavailable or timed out") from None
    if result.returncode:
        raise RuntimeError(f"{Path(args[0]).name} failed: " + result.stderr.decode(errors="replace")[-1200:])
    return result


def ff(args, cwd=None, timeout=240):
    return run(
        [settings().ffmpeg, "-hide_banner", "-nostdin", "-y", "-filter_complex_threads", "2", *args],
        cwd,
        timeout,
    )


def probe(path, uploaded=False):
    args = ["-f", "mov"] if uploaded else []
    return json.loads(
        run(
            [
                settings().ffprobe,
                "-v",
                "error",
                "-protocol_whitelist",
                "file,pipe",
                *args,
                "-show_format",
                "-show_streams",
                "-of",
                "json",
                path,
            ]
        ).stdout
    )


def duration(path):
    return float(probe(path)["format"]["duration"])


def proxy(path, target):
    ff(
        [
            "-protocol_whitelist",
            "file,pipe",
            "-i",
            path,
            "-vf",
            "scale=-2:480,fps=12",
            "-c:v",
            "libx264",
            "-preset",
            "veryfast",
            "-b:v",
            "500k",
            "-maxrate",
            "800k",
            "-bufsize",
            "1200k",
            "-c:a",
            "aac",
            "-b:a",
            "64k",
            target,
        ]
    )
    return target


def audio_stats(path):
    text = ff(["-i", path, "-vn", "-af", "volumedetect", "-f", "null", "-"]).stderr.decode(errors="replace")
    return {key: float(re.search(key + r"_volume: ([-\w.]+) dB", text).group(1)) for key in ("mean", "max")}


def cuts(path):
    text = ff(
        [
            "-protocol_whitelist",
            "file,pipe",
            "-i",
            path,
            "-an",
            "-vf",
            "scale=160:-2,select='gt(scene,0.27)',showinfo",
            "-f",
            "null",
            "-",
        ]
    ).stderr.decode(errors="replace")
    return [float(x) for x in re.findall(r"pts_time:\s*([\d.]+)", text)]


def check_upload(path):
    with path.open("rb") as f:
        if f.read(12)[4:8] != b"ftyp":
            raise ValueError("Expected an MP4/MOV container")
    info = probe(path, uploaded=True)
    v = next((x for x in info["streams"] if x["codec_type"] == "video"), {})
    if not (
        0 < v.get("width", 0) <= 4096
        and 0 < v.get("height", 0) <= 4096
        and 1 <= float(info["format"]["duration"]) <= 120
    ):
        raise ValueError("Reference must be a 1–120 second video, maximum 4096 pixels per side")
    return info
