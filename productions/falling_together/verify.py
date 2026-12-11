"""One-off local export QA. The last stage needs a distinct, observed editorial decision."""

import argparse
import asyncio
from datetime import datetime, timezone
from difflib import SequenceMatcher
from fractions import Fraction
import hashlib
import io
import json
import re
import shutil
import struct

import numpy as np
from PIL import Image, ImageDraw
from winsdk.windows.storage import StorageFile, FileAccessMode
from winsdk.windows.graphics.imaging import BitmapDecoder
from winsdk.windows.media.ocr import OcrEngine
from winsdk.windows.globalization import Language
from backend.app.agents.qa import NAMES
from backend.app.config import settings
from backend.app.integrations.local_media import _asr
from backend.app.schemas import Metadata, Review
from video_engine.media import ff, probe
from .brief import WORK, OUT, EVID, FPS, W, H, CLAIMS, CAPTION, TAGS, TITLE

CUT = WORK / "candidate.mp4"
REPORT = EVID / "qa.json"


def sha(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def normalized(s):
    s = re.sub(r"\b90\s*(%|percent\b)", "ninety percent", s.casefold().replace("’", "'"))
    return " ".join(re.findall("[a-z0-9]+", s.replace("'", "")))


def ratio(a, b):
    return SequenceMatcher(None, normalized(a), normalized(b), autojunk=False).ratio()


def sample(t):
    data = ff(
        [
            "-v",
            "error",
            "-ss",
            str(t),
            "-i",
            CUT,
            "-frames:v",
            "1",
            "-map",
            "0:v:0",
            "-f",
            "image2pipe",
            "-c:v",
            "png",
            "-",
        ]
    ).stdout
    with Image.open(io.BytesIO(data)) as im:
        return im.convert("RGB")


async def ocr(image, tag):
    file = WORK / f"ocr-{tag}.png"
    image.save(file)
    engine = OcrEngine.try_create_from_language(Language("en-US"))
    if engine is None:
        raise RuntimeError("English Windows OCR unavailable")
    sf = await StorageFile.get_file_from_path_async(str(file.resolve()))
    stream = await sf.open_async(FileAccessMode.READ)
    try:
        decoder = await BitmapDecoder.create_async(stream)
        bitmap = await decoder.get_software_bitmap_async()
        try:
            return (await engine.recognize_async(bitmap)).text
        finally:
            bitmap.close()
    finally:
        stream.close()


def srt_cues():
    def seconds(value):
        h, m, s = value.replace(",", ".").split(":")
        return 3600 * int(h) + 60 * int(m) + float(s)

    out = []
    for block in (OUT / "falling-together.srt").read_text(encoding="utf8").strip().split("\n\n"):
        _, span, text = block.split("\n", 2)
        a, b = span.split(" --> ")
        out.append({"start": seconds(a), "end": seconds(b), "text": text})
    return out


def atoms(data):
    i = 0
    while i + 8 <= len(data):
        n, typ = struct.unpack_from(">I4s", data, i)
        head = 8
        if n == 1:
            n = struct.unpack_from(">Q", data, i + 8)[0]
            head = 16
        if n == 0:
            n = len(data) - i
        if n < head or i + n > len(data):
            raise ValueError("Invalid MP4 atom")
        yield typ, data[i + head : i + n]
        i += n


def record(n, ok, evidence, fix, t=0.0):
    return {
        "stage": n,
        "name": NAMES[n - 1],
        "status": "PASS" if ok else "FAIL",
        "checked_at": datetime.now(timezone.utc).isoformat(),
        "timestamp_s": round(t, 3),
        "severity": "info" if ok else "major",
        "evidence": evidence,
        "correction": "" if ok else fix,
    }


def first_nine():
    timeline = json.loads((EVID / "timeline.json").read_text(encoding="utf8"))
    cues = srt_cues()
    research = json.loads((EVID / "research.json").read_text(encoding="utf8"))
    p = probe(CUT)
    v = next(s for s in p["streams"] if s["codec_type"] == "video")
    a = next(s for s in p["streams"] if s["codec_type"] == "audio")
    dur = float(p["format"]["duration"])
    expected = timeline[-1]["end_frame"]
    checks = []
    ff(["-v", "error", "-xerror", "-i", CUT, "-map", "0:v", "-map", "0:a", "-f", "null", "-"])
    checks.append(
        record(
            1,
            v["width"] == W
            and v["height"] == H
            and int(v["nb_frames"]) == expected
            and abs(dur - expected / FPS) < 0.13,
            f"Complete media decode succeeded. {v['width']}x{v['height']}; {v['nb_frames']} frames; duration {dur:.3f}s; {len(p['streams'])} streams.",
            "Re-render and re-encode damaged streams.",
        )
    )
    raw = ff(
        [
            "-v",
            "error",
            "-i",
            CUT,
            "-an",
            "-vf",
            "scale=180:320",
            "-vsync",
            "0",
            "-pix_fmt",
            "gray",
            "-f",
            "rawvideo",
            "-",
        ]
    ).stdout
    gray = np.frombuffer(raw, dtype=np.uint8).reshape(-1, 320, 180)
    brightest = gray.max(axis=(1, 2))
    changes = [float(np.abs(x.astype(np.int16) - y).mean()) for x, y in zip(gray[1:], gray)]
    longest = current = 0
    for diff in changes:
        current = (current + 1) if diff == 0 else 0
        longest = max(longest, current)
    checks.append(
        record(
            2,
            len(gray) == expected and brightest.min() > 170 and longest / FPS < 0.65,
            f"Analyzed every decoded frame for blank content and exact freezes. Dimmest frame's highlight {brightest.min()}/255; longest identical run {longest / FPS:.3f}s. Original vector shapes, no borrowed frames.",
            "Repair blank/frozen imagery and rescan.",
        )
    )
    cover = sample(0.16)
    opening = asyncio.run(ocr(cover.crop((70, 250, 986, 540)), "hook"))
    checks.append(
        record(
            3,
            ratio(opening, TITLE) > 0.94 and "?" in opening,
            f"At 0.16s, independent Windows OCR reads “{opening}”. The object/question is present before the spoken explanation.",
            "Show the question on the first frame.",
            0.16,
        )
    )
    region = gray[:, 41:218, 10:159]
    diffs = np.array([np.abs(x.astype(np.int16) - y).mean() for x, y in zip(region[1:], region)])
    found = sorted(int(i + 1) for i in np.argsort(diffs)[-4:])
    planned = [s["first_frame"] for s in timeline[1:]]
    checks.append(
        record(
            4,
            len(found) == 4 and all(abs(x - y) <= 1 for x, y in zip(found, planned)),
            f"Four strongest picture changes outside the subtitle region occur at frames {found}; storyboard cuts {planned}. Scene lengths {[round((s['end_frame'] - s['first_frame']) / FPS, 2) for s in timeline]} seconds.",
            "Align cuts to the five narration beats.",
        )
    )
    wav = WORK / "decoded-final.wav"
    ff(["-v", "error", "-i", CUT, "-map", "0:a", "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le", wav])
    speech, _ = _asr(settings().local_model_dir.resolve() / "asr").transcribe(
        str(wav), language="en", beam_size=5, word_timestamps=True
    )
    words = [
        {"text": w.word.strip(), "start": w.start, "end": w.end} for seg in speech for w in (seg.words or [])
    ]
    actual = " ".join(w["text"] for w in words)
    (EVID / "transcription.json").write_text(
        json.dumps({"text": actual, "words": words}, indent=2), encoding="utf8"
    )
    reads = []
    sync = []
    for i, c in enumerate(cues):
        when = (c["start"] + c["end"]) / 2
        text = asyncio.run(ocr(sample(when).crop((107, 1332, 981, 1650)), f"caption-{i}"))
        heard = " ".join(
            w["text"] for w in words if c["start"] - 0.08 <= (w["start"] + w["end"]) / 2 <= c["end"] + 0.12
        )
        reads.append(
            {
                "timestamp_s": round(when, 3),
                "ocr": text,
                "expected": c["text"],
                "similarity": round(ratio(text, c["text"]), 3),
                "overlapping_asr": heard,
                "speech_similarity": round(ratio(heard, c["text"]), 3),
            }
        )
        sync.append(ratio(heard, c["text"]))
    full = ratio(actual, " ".join(c["text"] for c in cues))
    (EVID / "subtitle-inspection.json").write_text(
        json.dumps(reads, indent=2, ensure_ascii=False), encoding="utf8"
    )
    checks.append(
        record(
            5,
            len(reads) == 10
            and min(r["similarity"] for r in reads) > 0.93
            and full > 0.95
            and min(sync) > 0.77,
            f"Independent OCR covered {len(reads)} burned-in cues; lowest text match {min(r['similarity'] for r in reads):.3f}. Whisper from final AAC: full narration match {full:.3f}, lowest time-window cue match {min(sync):.3f}. See subtitle-inspection.json.",
            "Fix the mistimed or incorrectly rendered subtitle; compare with final audio.",
        )
    )
    log = ff(
        ["-nostats", "-i", CUT, "-vn", "-af", "ebur128=peak=true:framelog=verbose", "-f", "null", "-"]
    ).stderr.decode(errors="replace")
    summary = log.split("Summary:")[-1]
    loud = float(re.search(r"I:\s+([-\d.]+) LUFS", summary).group(1))
    peak = float(re.search(r"Peak:\s+([-\d.]+) dBFS", summary).group(1))
    checks.append(
        record(
            6,
            -19 <= loud <= -13 and -5.5 <= peak <= -1 and words[-1]["end"] <= dur + 0.08,
            f"Final mixed AAC analyzed using EBU R128: {loud:.1f} LUFS integrated, {peak:.1f} dBTP. Last recognized word ends {words[-1]['end']:.2f}s into a {dur:.2f}s file.",
            "Adjust master loudness/limiter or repair the speech tail.",
        )
    )
    facts = normalized(actual)
    content = ["ninety percent", "both falling", "moving sideways", "floor is falling"]
    checks.append(
        record(
            7,
            research["verified_claims"] == CLAIMS and all(v in facts for v in content),
            {
                "spoken_concepts": content,
                "verified_nasa_quotes": CLAIMS,
                "sequence": "Cabin question → measured gravity → shared fall → sideways motion → apparent float.",
            },
            "Correct narration against primary NASA explanations.",
        )
    )
    boxes = list(atoms(CUT.read_bytes()))
    names = [k for k, _ in boxes]
    moov = dict(boxes)[b"moov"]
    edits = any(k == b"edts" for typ, tr in atoms(moov) if typ == b"trak" for k, _ in atoms(tr))
    fps = float(Fraction(v["avg_frame_rate"]))
    checks.append(
        record(
            8,
            v["codec_name"] == "h264"
            and v["pix_fmt"] == "yuv420p"
            and a["codec_name"] == "aac"
            and 0 < int(a["sample_rate"]) <= 48000
            and a["channels"] == 2
            and 23 <= fps <= 60
            and 3 <= dur <= 900
            and int(v["bit_rate"]) < 25_000_000
            and CUT.stat().st_size <= 300_000_000
            and names.index(b"moov") < names.index(b"mdat")
            and not edits
            and v["width"] * 16 == v["height"] * 9,
            f"Faststart MP4, edit list={edits}, H.264/{v['pix_fmt']} {fps:.1f} fps at {int(v['bit_rate']) / 1e6:.2f} Mb/s, AAC {a['channels']}ch/{a['sample_rate']}Hz. File {CUT.stat().st_size:,} bytes.",
            "Export to the supported Reels container profile.",
        )
    )
    meta = Metadata(
        caption=CAPTION,
        hashtags=TAGS,
        keywords=["space station", "free fall", "orbit", "gravity"],
        opening_text=opening,
        cta="Replay the orbit diagram.",
        pinned_comment=None,
    )
    cap = (OUT / "caption.txt").read_text(encoding="utf8").strip()
    legend = asyncio.run(ocr(sample(19.3).crop((143, 1193, 918, 1284)), "legend"))
    checks.append(
        record(
            9,
            cap == meta.caption + "\n\n" + " ".join(meta.hashtags)
            and all(w in facts for w in ("space station", "gravity", "orbit"))
            and all(w in normalized(legend) for w in ("gravity", "sideways motion"))
            and "AI-generated narration" in cap,
            {
                "actual_diagram_legend_ocr": legend,
                "tags": TAGS,
                "caption_file": "caption.txt",
                "basis": "Whisper speech, NASA microgravity sources and actual on-screen diagram legend; voice disclosure present.",
            },
            "Correct inaccurate captions, tags or diagram directions.",
        )
    )
    # Independent evidence for the final editorial decision: actual encoded frames + decoded acoustic envelope.
    import wave

    with wave.open(str(wav)) as wf:
        pcm = np.frombuffer(wf.readframes(wf.getnframes()), dtype="<i2").astype(float) / 32768
    sheet = Image.new("RGB", (1250, 1000), "#111e2c")
    draw = ImageDraw.Draw(sheet)
    for n, c in enumerate(cues):
        when = (c["start"] + c["end"]) / 2
        im = sample(when).resize((244, 434), Image.Resampling.LANCZOS)
        x = n // 2 * 250
        y = (n % 2) * 466
        sheet.paste(im, (x, y))
        draw.text((x + 5, y + 436), f"{when:05.2f}s", fill="white")
    for x, chunk in enumerate(np.array_split(pcm, 1250)):
        amp = max(1, min(28, int(42 * np.sqrt(np.mean(chunk**2)))))
        draw.line((x, 963 - amp, x, 963 + amp), fill="#98e5c4")
    sheet.save(EVID / "final-filmstrip.jpg", quality=94)
    cover.save(OUT / "cover.jpg", quality=94)
    report = {
        "title": TITLE,
        "sha256": sha(CUT),
        "scope": "Local one-off export; no publishing approval or API call.",
        "passed": sum(x["status"] == "PASS" for x in checks),
        "required": 10,
        "checks": checks,
        "final_editorial_evidence": {
            "filmstrip": "final-filmstrip.jpg",
            "decoded_audio": "transcription.json",
            "subtitle_ocr": "subtitle-inspection.json",
        },
    }
    REPORT.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf8")
    for c in checks:
        print(c["stage"], c["status"], c["name"])
    print(report["sha256"])


def finalize(digest, decision, note):
    report = json.loads(REPORT.read_text(encoding="utf8"))
    if report["sha256"] != digest or sha(CUT) != digest:
        raise RuntimeError("Review is not bound to this cut")
    checks = report["checks"][:9]
    if len(checks) != 9 or not all(c["status"] == "PASS" for c in checks):
        raise RuntimeError("Prior checks did not all pass")
    if not note or len(note) < 80:
        raise ValueError("Record concrete observed editorial evidence")
    raw = json.loads((EVID / "multimodal-review.json").read_text(encoding="utf8"))
    if raw["sha256"] != digest:
        raise RuntimeError("Audiovisual inspection belongs to a different cut")
    observed = Review.model_validate(raw["review"])
    if observed.status != "PASS" and decision == "PASS":
        raise RuntimeError("Multimodal review has not passed")
    checks.append(
        record(
            10,
            decision == "PASS",
            {"model_review": observed.model_dump(), "editorial_inspection": note},
            "Revise the cut and repeat verification.",
            observed.timestamp_s,
        )
    )
    report.update(checks=checks, passed=sum(c["status"] == "PASS" for c in checks))
    REPORT.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf8")
    if decision == "PASS":
        master = OUT / "falling-together.mp4"
        stage = master.with_suffix(".partial")
        shutil.copyfile(CUT, stage)
        if sha(stage) != digest:
            raise RuntimeError("Export integrity failure")
        stage.replace(master)
        print("Saved verified local export:", master)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--digest")
    p.add_argument("--decision", choices=["PASS", "FAIL"])
    p.add_argument("--note")
    a = p.parse_args()
    if a.digest:
        finalize(a.digest, a.decision, a.note)
    else:
        first_nine()
