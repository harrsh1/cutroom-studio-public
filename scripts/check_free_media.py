"""Real offline acceptance check. Writes artefacts, never creates an account or publishes."""

import argparse
import json
import math
from pathlib import Path
import sys
from time import monotonic

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from backend.app.config import settings
from backend.app.integrations.ai import AI
from backend.app.schemas import Review, StyleReading
from video_engine.media import duration, ff, probe
from scripts.free_profile import sample


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument(
        "--reuse-visuals", action="store_true", help="Resume from already generated local smoke assets"
    )
    args = cli.parse_args()
    c = settings()
    if c.media_backend != "local" or c.environment == "production":
        raise SystemExit("Use a local studio configuration")
    output = ROOT / ".runtime/free-evidence"
    output.mkdir(parents=True, exist_ok=True)
    ai = AI()
    # Deliberately leave no usable hosted credentials in this process.
    for key in ("openai_api_key", "runway_api_key", "gemini_api_key"):
        setattr(c, key, "")
    sample()
    c.local_video_width, c.local_video_height, c.local_video_frames, c.local_video_steps = 160, 288, 9, 4
    timings = {}
    for kind, filename in [("image", "still.png"), ("video", "clip.mp4")]:
        if args.reuse_visuals:
            if not (output / filename).is_file():
                raise RuntimeError("Missing prior generated smoke asset")
            continue
        start = monotonic()
        getattr(ai, kind)(
            "A luminous golden circle moving slowly across folded blue paper, soft studio lighting",
            output / filename,
        )
        timings[kind] = round(monotonic() - start, 2)
    master = output / "offline-media-check.mp4"
    seconds = duration(c.voice_sample)
    repeats = max(0, math.ceil(seconds / duration(output / "clip.mp4")) - 1)
    ff(
        [
            "-stream_loop",
            str(repeats),
            "-i",
            output / "clip.mp4",
            "-i",
            c.voice_sample,
            "-map",
            "0:v",
            "-map",
            "1:a",
            "-c:v",
            "copy",
            "-c:a",
            "aac",
            "-ar",
            "48000",
            "-t",
            f"{seconds:.6f}",
            "-movflags",
            "+faststart",
            master,
        ]
    )
    with ai.reviewing():
        reading = ai.watch(
            "reference",
            master,
            "Describe the observed shot and sound. Mark absent subtitles and unknowns explicitly.",
            {},
            StyleReading,
        )
        evidence = ai.watch(
            "qa:10",
            master,
            "Identify the spoken words and the visual shapes/colours that can be seen. Judge audiovisual quality; a warning or failure is a valid result.",
            {},
            Review,
        )
    report = {
        "mode": "actual local inference; reduced size/step count; no publish or approval",
        "tts": "Kokoro-82M af_heart",
        "transcript": ai.transcribe(c.voice_sample)["text"],
        "render_seconds": timings,
        "reused_generated_visuals": args.reuse_visuals,
        "streams": [s["codec_name"] for s in probe(master)["streams"]],
        "reference": reading.model_dump(),
        "review": evidence.model_dump(),
    }
    (output / "report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
