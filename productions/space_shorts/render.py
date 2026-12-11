import argparse, json, subprocess
from .episodes import EPISODES, paths
from .art import W, H, FPS, frame
from backend.app.config import settings
from video_engine.media import ff


def render(slug):
    out, ev, work = paths(slug)
    timeline = json.loads((ev / "timeline.json").read_text(encoding="utf-8"))
    if not (ev / "research.json").is_file():
        raise ValueError("Source verification required")
    pic = work / "picture.mp4"
    duration = timeline[-1]["end_frame"] / FPS
    args = [
        settings().ffmpeg,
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
        str(pic),
    ]
    with subprocess.Popen(args, stdin=subprocess.PIPE) as proc:
        for idx, sc in enumerate(timeline):
            for f in range(sc["first_frame"], sc["end_frame"]):
                proc.stdin.write(frame(slug, idx, sc, f).tobytes())
        proc.stdin.close()
        if proc.wait():
            raise RuntimeError("Picture encoding failed")
    ff(
        [
            "-i",
            pic,
            "-i",
            work / "narration.wav",
            "-i",
            work / "bed.wav",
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
            "-t",
            f"{duration:.6f}",
            "-metadata",
            f"title={EPISODES[slug]['title']}",
            work / "candidate.mp4",
        ]
    )
    print(slug, ":", duration, "seconds rendered", flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("slugs", nargs="*")
    args = p.parse_args()
    for slug in args.slugs or EPISODES:
        render(slug)
