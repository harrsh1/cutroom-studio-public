"""All ten stages are mandatory. Inspection failures produce blocking evidence."""

import hashlib
import json
import re
from difflib import SequenceMatcher
from fractions import Fraction
from ..db import now
from ..schemas import Review, Metadata
from video_engine.media import audio_stats, ff, probe, proxy

NAMES = (
    "Technical integrity",
    "Visual artifacts",
    "Opening hook",
    "Editing and transitions",
    "Subtitles and transcription",
    "Audio quality",
    "Story and factual accuracy",
    "Platform compatibility",
    "Caption and hashtags",
    "Final audiovisual review",
)


def fingerprint(render, metadata):
    return hashlib.sha256(
        (render["sha256"] + json.dumps(metadata, sort_keys=True, ensure_ascii=False)).encode()
    ).hexdigest()


def result(ok, evidence, fix):
    return Review(
        status="PASS" if ok else "FAIL",
        timestamp_s=0,
        severity="info" if ok else "major",
        evidence=evidence,
        correction="" if ok else fix,
    )


def inspect(ai, master, work, ctx):
    info = probe(master)
    v = next((x for x in info["streams"] if x["codec_type"] == "video"), {})
    a = next((x for x in info["streams"] if x["codec_type"] == "audio"), {})
    dur = float(info["format"]["duration"])
    preview = proxy(master, work / "review.mp4")
    timeline = ctx["timeline"]
    review_context = {
        **ctx,
        "timeline": {
            "fps": timeline["fps"],
            "layout": timeline["layout"],
            "scenes": [
                {k: s[k] for k in ("scene", "frames", "narration", "transition")} for s in timeline["scenes"]
            ],
        },
    }

    def watch(i, instruction):
        review = ai.watch(
            f"qa:{i}",
            preview,
            instruction + " Give timestamped concrete evidence; return WARNING for uncertainty.",
            review_context,
            Review,
        )
        if review.timestamp_s > dur + 0.25:
            return result(False, "Review cited a timestamp outside the rendered media.", "Repeat inspection.")
        return review

    def technical():
        ff(["-v", "error", "-xerror", "-i", master, "-f", "null", "-"])
        target = timeline["target_seconds"]
        return result(
            v.get("width") == ctx["timeline"]["width"]
            and v.get("height") == ctx["timeline"]["height"]
            and bool(a)
            and abs(dur - target) <= max(3, target * 0.25),
            f"Full stream decoded; {v.get('width')} x {v.get('height')}, audio {a.get('codec_name')}, {dur:.2f}s vs target {target}s.",
            f"Adjust narration length to target {target}s and re-render at target settings.",
        )

    def subtitles():
        words = lambda t: " ".join(re.findall(r"\w+", t.lower()))
        written = " ".join(s["narration"] for s in ctx["script"]["scenes"])
        similarity = SequenceMatcher(
            None, words(written), words(ctx["transcript"]["text"]), autojunk=False
        ).ratio()
        if similarity < 0.86:
            return result(
                False,
                f"Whisper to script similarity {similarity:.3f}.",
                "Regenerate voiceover and subtitles.",
            )
        return watch(
            5,
            "Inspect actual burned-in subtitles for accuracy against speech, timing, readability, and safe margins.",
        )

    def sound():
        stats = audio_stats(master)
        return result(
            -32 < stats["mean"] < -8 and stats["max"] < -0.1,
            f"Measured mean {stats['mean']} dBFS, peak {stats['max']} dBFS.",
            "Rebalance mix or limit true peaks.",
        )

    def compatibility():
        with master.open("rb") as f:
            header = f.read(2_000_000)
        fps = float(Fraction(v.get("avg_frame_rate", "0")))
        ok = (
            3 <= dur <= 900
            and master.stat().st_size <= 300_000_000
            and v.get("codec_name") == "h264"
            and a.get("codec_name") == "aac"
            and v.get("pix_fmt") == "yuv420p"
            and v.get("width", 10000) <= 1920
            and 23 <= fps <= 60
            and 0 < int(a.get("sample_rate", 0)) <= 48000
            and a.get("channels") in {1, 2}
            and int(v.get("bit_rate", 99999999)) <= 25_000_000
            and 0 <= header.find(b"moov") < header.find(b"mdat")
            and v.get("field_order", "unknown") in {"progressive", "unknown"}
        )
        return result(
            ok,
            f"{dur:.2f}s, {fps:.2f} fps, {v.get('codec_name')}/{a.get('codec_name')}, {master.stat().st_size} bytes; faststart and stream limits checked.",
            "Encode a compliant faststart MP4.",
        )

    def caption():
        Metadata.model_validate(ctx["metadata"])
        return watch(
            9,
            "Compare each hashtag, caption, opening text, and CTA with what is actually said and shown. Check AI voice disclosure.",
        )

    stages = [
        technical,
        lambda: watch(
            2, "Inspect frames for generated artifacts, distortion, unexpected black frames or logos."
        ),
        lambda: watch(
            3, "Judge specificity and readability of the first 3 seconds against the selected hook."
        ),
        lambda: watch(4, "Inspect pacing, cuts, fades, abrupt truncation and correspondence to storyboard."),
        subtitles,
        sound,
        lambda: watch(
            7,
            "Check the observed narrative against cited source excerpts and script. Fail unsupported claims or misleading illustrations.",
        ),
        compatibility,
        caption,
        lambda: watch(
            10,
            "Act as a final audiovisual editor. Review voice, music, visuals, originality, safety, overall cohesion and suitability for public release.",
        ),
    ]
    out = []
    for i, stage in enumerate(stages, 1):
        try:
            review = stage()
        except Exception as exc:
            review = result(
                False,
                f"Inspection did not complete ({type(exc).__name__}).",
                "Restore inspection capability and repeat this check.",
            )
        out.append({"stage": i, "name": NAMES[i - 1], "checked_at": now().isoformat(), **review.model_dump()})
    return out


def passed(checks):
    return (
        len(checks) == 10
        and {x["stage"] for x in checks} == set(range(1, 11))
        and all(x["status"] == "PASS" and x["evidence"] for x in checks)
    )
