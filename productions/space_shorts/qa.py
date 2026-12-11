"""Decode and independently inspect each candidate; final copies require ten passes."""

import argparse, asyncio, io, json, math, re
from difflib import SequenceMatcher
from fractions import Fraction
import numpy as np
from PIL import Image, ImageDraw
from backend.app.config import settings
from backend.app.integrations.ai import AI
from backend.app.integrations.local_media import _asr
from backend.app.schemas import Metadata, Review
from productions.falling_together.verify import atoms, record, sha
from video_engine.media import ff, probe, proxy
from .episodes import EPISODES, paths
from .art import FPS, W, H


def norm(s):
    t = " ".join(re.findall(r"[a-z0-9]+", s.casefold().replace("’", "").replace("'", "")))
    for words, digits in [("twenty five", "225"), ("forty three", "243")]:
        t = re.sub(r"\btwo hundred (?:and )?" + words + r"\b", digits, t)
    return t


def match(a, b):
    return SequenceMatcher(None, norm(a), norm(b), autojunk=False).ratio()


def frame_at(cut, seconds):
    data = ff(
        [
            "-v",
            "error",
            "-ss",
            str(seconds),
            "-i",
            cut,
            "-map",
            "0:v",
            "-frames:v",
            "1",
            "-f",
            "image2pipe",
            "-c:v",
            "png",
            "-",
        ]
    ).stdout
    with Image.open(io.BytesIO(data)) as im:
        return im.convert("RGB")


async def ocr(im, work):
    from winsdk.windows.globalization import Language
    from winsdk.windows.media.ocr import OcrEngine
    from winsdk.windows.storage import StorageFile, FileAccessMode
    from winsdk.windows.graphics.imaging import BitmapDecoder

    p = work / "readback.png"
    im.save(p)
    eng = OcrEngine.try_create_from_language(Language("en-US"))
    if eng is None:
        raise RuntimeError("Windows English OCR unavailable")
    stream = await (await StorageFile.get_file_from_path_async(str(p.resolve()))).open_async(
        FileAccessMode.READ
    )
    try:
        dec = await BitmapDecoder.create_async(stream)
        bmp = await dec.get_software_bitmap_async()
        try:
            return (await eng.recognize_async(bmp)).text
        finally:
            bmp.close()
    finally:
        stream.close()


def srt(path):
    def sec(t):
        h, m, s = t.replace(",", ".").split(":")
        return float(h) * 3600 + float(m) * 60 + float(s)

    rows = []
    for blk in path.read_text(encoding="utf8").strip().split("\n\n"):
        _, t, line = blk.split("\n", 2)
        a, b = t.split(" --> ")
        rows.append((sec(a), sec(b), line))
    return rows


def numerical_visual(slug, shots, work):
    if slug == "mars-blue-hour":
        a = np.asarray(shots[1]).astype("int16")
        hue = lambda x: round(float(np.median(a[924:943, x : x + 15, 2] - a[924:943, x : x + 15, 0])), 1)
        near, far = hue(711), hue(166)
        return near > 15 and far < -30, {"blue_minus_red_near_sun": near, "blue_minus_red_distant_sky": far}
    if slug == "venus-clock-race":
        numbers = asyncio.run(ocr(shots[4].crop((98, 773, 500, 1227)).resize((302, 341)), work))
        return "225" in numbers and "243" in numbers, {"final_number_card_ocr": numbers}
    result = []
    for im in shots[1:4]:
        a = np.asarray(im).astype(np.int16)
        area = a[690:1245, 168:875, :]
        r, g, b = area.transpose(2, 0, 1)
        gold = (r > 195) & (g > 150) & (b < 146) & (r - b > 95)
        # Identify the compact near-side dot, excluding the dashed radial guide.
        mask = Image.fromarray(gold.astype("uint8") * 255)
        from PIL import ImageFilter

        clean = np.asarray(mask.filter(ImageFilter.MinFilter(5))) > 0
        ys, xs = np.where(clean)
        if not len(xs):
            return False, {"error": "Near-side marker not detected"}
        gx = float(np.median(xs)) + 168
        gy = float(np.median(ys)) + 690
        box = im.crop((int(gx) - 99, int(gy) - 99, int(gx) + 100, int(gy) + 100))
        rgb = np.asarray(box).astype(np.int16)
        r, g, b = rgb.transpose(2, 0, 1)
        neutral = (r > 100) & (g > 95) & (b > 107) & (abs(b - r) < 34) & (abs(r - g) < 30)
        yy, xx = np.where(neutral)
        if len(xx) < 100:
            return False, {"error": "Lunar disk not detected"}
        mx = np.median(xx) + int(gx) - 99
        my = np.median(yy) + int(gy) - 99
        result.append(round(math.hypot(mx - 517, my - 973) - math.hypot(gx - 517, gy - 973), 1))
    return min(result) > 5, {"marker_closer_to_earth_than_disk_center_px": result}


def audit(slug):
    ep = EPISODES[slug]
    out, ev, work = paths(slug)
    cut = work / "candidate.mp4"
    timeline = json.loads((ev / "timeline.json").read_text(encoding="utf8"))
    research = json.loads((ev / "research.json").read_text(encoding="utf8"))
    cues = srt(out / "subtitles.srt")
    checks = []
    p = probe(cut)
    v = next(s for s in p["streams"] if s["codec_type"] == "video")
    a = next(s for s in p["streams"] if s["codec_type"] == "audio")
    frames = int(v["nb_frames"])
    dur = float(p["format"]["duration"])
    expected = timeline[-1]["end_frame"]
    ff(["-v", "error", "-xerror", "-i", cut, "-map", "0:v", "-map", "0:a", "-f", "null", "-"])
    checks.append(
        record(
            1,
            frames == expected and abs(dur - expected / FPS) < 0.14 and (v["width"], v["height"]) == (W, H),
            f"All {frames} frames and the full audio stream decoded. Native {v['width']}x{v['height']}, runtime {dur:.3f}s.",
            "Re-encode master.",
        )
    )
    raw = ff(
        [
            "-v",
            "error",
            "-i",
            cut,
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
    gray = np.frombuffer(raw, dtype="uint8").reshape(-1, 320, 180)
    video = gray[:, 45:225, 10:160]
    motion = np.array([float(np.abs(x.astype("int16") - y).mean()) for x, y in zip(gray[1:], gray)])
    low = int(gray.max(axis=(1, 2)).min())
    freeze = run = 0
    for d in motion:
        run = run + 1 if d == 0 else 0
        freeze = max(freeze, run)
    checks.append(
        record(
            2,
            len(gray) == frames and low > 165 and freeze / FPS < 1,
            f"Checked {len(gray)} decoded frames. Minimum peak luma {low}/255; longest identical-picture run {freeze / FPS:.3f}s. Filmstrip saved for separate visual inspection.",
            "Inspect blank/frozen pictures.",
        )
    )
    cover = frame_at(cut, 0.18)
    cover.save(out / "cover.jpg", quality=94)
    opening = asyncio.run(ocr(cover.crop((65, 283, 982, 619)), work))
    checks.append(
        record(
            3,
            match(opening, ep["title"]) > 0.94 and "?" in opening,
            f"Independent OCR of opening at 0.18s reads: {opening}. Hook supplies a prediction/puzzle before the answer.",
            "Repair the first-frame question.",
            0.18,
        )
    )
    heads = gray[:, 48:103, 13:160]
    changes = np.array([np.abs(x.astype("int16") - y).mean() for x, y in zip(heads[1:], heads)])
    found = sorted((np.argsort(changes)[-4:] + 1).tolist())
    planned = [s["first_frame"] for s in timeline[1:]]
    checks.append(
        record(
            4,
            all(abs(x - y) <= 1 for x, y in zip(found, planned)),
            {"exact_storyboard_cut_frames": planned, "observed_four_strongest_heading_cuts": found},
            "Align visual beats to narration.",
        )
    )
    wav = work / "decoded.wav"
    ff(["-i", cut, "-vn", "-ac", "1", "-ar", "16000", wav])
    segments, _ = _asr(settings().local_model_dir.resolve() / "asr").transcribe(
        str(wav), language="en", beam_size=5, word_timestamps=True
    )
    words = [
        {"word": w.word.strip(), "start": w.start, "end": w.end} for s in segments for w in (s.words or [])
    ]
    heard = " ".join(w["word"] for w in words)
    reads = []
    stills = []
    for start, end, subtitle in cues:
        t = (start + end) / 2
        im = frame_at(cut, t)
        stills.append(im.resize((207, 368), Image.Resampling.LANCZOS))
        text = asyncio.run(ocr(im.crop((97, 1320, 951, 1620)), work))
        local = " ".join(
            w["word"] for w in words if start - 0.13 <= (w["start"] + w["end"]) / 2 <= end + 0.13
        )
        reads.append(
            {
                "start": start,
                "end": end,
                "subtitle": subtitle,
                "ocr": text,
                "ocr_match": round(match(text, subtitle), 3),
                "asr_in_window": local,
                "speech_match": round(match(local, subtitle), 3),
            }
        )
    accuracy = match(heard, " ".join(c[2] for c in cues))
    (ev / "speech-and-subtitles.json").write_text(
        json.dumps({"asr": heard, "words": words, "cues": reads}, ensure_ascii=False, indent=2),
        encoding="utf8",
    )
    checks.append(
        record(
            5,
            len(cues) == sum(len(s["lines"]) for s in ep["scenes"])
            and min(r["ocr_match"] for r in reads) > 0.93
            and accuracy > 0.94
            and min(r["speech_match"] for r in reads) > 0.74,
            {
                "cues_seen": len(cues),
                "final_AAC_transcript_match": round(accuracy, 3),
                "lowest_burned_subtitle_match": min(r["ocr_match"] for r in reads),
                "lowest_timed_voice_match": min(r["speech_match"] for r in reads),
            },
            "Correct subtitle or mispronounced/misaligned voice.",
        )
    )
    summary = (
        ff(["-nostats", "-i", cut, "-vn", "-af", "ebur128=peak=true:framelog=verbose", "-f", "null", "-"])
        .stderr.decode(errors="replace")
        .split("Summary:")[-1]
    )
    loud = float(re.search(r"I:\s+([-\d.]+) LUFS", summary)[1])
    peak = float(re.search(r"Peak:\s+([-\d.]+) dBFS", summary)[1])
    checks.append(
        record(
            6,
            -19 <= loud <= -13 and -7 <= peak <= -1 and words[-1]["end"] <= dur + 0.15,
            f"Final AAC: {loud} LUFS integrated, {peak} dBTP, final spoken word ends at {words[-1]['end']:.2f}s.",
            "Repair levels or truncation.",
        )
    )
    shots = [frame_at(cut, (s["first_frame"] + s["end_frame"]) / (2 * FPS)) for s in timeline]
    visual_ok, vis = numerical_visual(slug, shots, work)
    concepts = {term: norm(term) in norm(heard) for term in ep["concepts"]}
    checks.append(
        record(
            7,
            research["verified_excerpts"] == ep["quotes"] and all(concepts.values()) and visual_ok,
            {
                "spoken_concepts": concepts,
                "source": research["fact_source"],
                "source_quotes": ep["quotes"],
                "measured_diagram": vis,
            },
            "Correct unsupported speech or inaccurate diagram.",
        )
    )
    boxes = list(atoms(cut.read_bytes()))
    names = [k for k, _ in boxes]
    edits = any(k == b"edts" for t, tr in atoms(dict(boxes)[b"moov"]) if t == b"trak" for k, _ in atoms(tr))
    ok = (
        v["codec_name"] == "h264"
        and v["pix_fmt"] == "yuv420p"
        and a["codec_name"] == "aac"
        and a["channels"] == 2
        and int(a["sample_rate"]) == 48000
    )
    checks.append(
        record(
            8,
            ok
            and float(Fraction(v["avg_frame_rate"])) == FPS
            and int(v["bit_rate"]) <= 25_000_000
            and 3 <= dur <= 900
            and cut.stat().st_size <= 300_000_000
            and names.index(b"moov") < names.index(b"mdat")
            and not edits,
            f"H.264/yuv420p, 9:16, {FPS}fps, AAC stereo 48kHz, front moov, edit lists={edits}; {cut.stat().st_size:,} bytes.",
            "Re-encode for Reels.",
        )
    )
    m = Metadata(
        caption=ep["caption"],
        hashtags=ep["tags"],
        keywords=ep["concepts"],
        opening_text=opening,
        cta=ep["cta"],
        pinned_comment=None,
    )
    checks.append(
        record(
            9,
            (out / "caption.txt").read_text(encoding="utf8").strip()
            == m.caption + "\n\n" + " ".join(m.hashtags)
            and all(concepts.values())
            and visual_ok
            and "AI-generated narration" in m.caption,
            {
                "caption": m.caption,
                "hashtags": m.hashtags,
                "basis": "actual speech, independently measured visual demonstration and linked NASA source",
            },
            "Remove any tags or caption claims not supported by the cut.",
        )
    )
    strip = Image.new("RGB", (207 * len(shots), 390), "#111b29")
    dr = ImageDraw.Draw(strip)
    for i, im in enumerate(shots):
        strip.paste(im.resize((207, 368), Image.Resampling.LANCZOS), (207 * i, 0))
        dr.text(
            (207 * i + 5, 372),
            f"{(timeline[i]['first_frame'] + timeline[i]['end_frame']) / (2 * FPS):.2f}s",
            fill="white",
        )
    strip.save(ev / "filmstrip.jpg", quality=94)
    report = {
        "slug": slug,
        "title": ep["title"],
        "sha256": sha(cut),
        "duration": dur,
        "scope": "local export only",
        "checks": checks,
        "passed": sum(c["status"] == "PASS" for c in checks),
    }
    (ev / "qa.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf8")
    print(slug, "first nine:", [(c["stage"], c["status"]) for c in checks], flush=True)


def review_batch(slugs):
    ai = AI()
    with ai.reviewing():
        for slug in slugs:
            ep = EPISODES[slug]
            out, ev, work = paths(slug)
            cut = work / "candidate.mp4"
            q = json.loads((ev / "qa.json").read_text(encoding="utf8"))
            if q["sha256"] != sha(cut) or not all(c["status"] == "PASS" for c in q["checks"][:9]):
                print(slug, "blocked before final review", flush=True)
                continue
            result = ai.watch(
                "qa:10",
                proxy(cut, work / "proxy.mp4"),
                "Review the actual animated short and audio for release. Each contact-sheet tile is a separate sampled frame; "
                "sheet borders and timestamp labels are evidence annotations, not part of the video. Inspect hook, voice intelligibility, "
                "legible subtitles, diagram accuracy and ending payoff. Cite a specific shot or spoken phrase and its time. "
                "Flag a major conflict between the narration and picture.",
                {"science_references": ep["quotes"]},
                Review,
            )
            valid = result.timestamp_s <= q["duration"] + 0.12
            item = record(
                10,
                result.status == "PASS" and valid,
                result.model_dump(),
                "Correct the audiovisual issue before release.",
                result.timestamp_s,
            )
            if valid and result.status == "WARNING":
                item["status"] = "WARNING"
            q["checks"] = q["checks"][:9] + [item]
            q["passed"] = sum(c["status"] == "PASS" for c in q["checks"])
            (ev / "qa.json").write_text(json.dumps(q, ensure_ascii=False, indent=2), encoding="utf8")
            print(slug, "final audiovisual review:", item["status"], result.evidence, flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--review", action="store_true")
    p.add_argument("slugs", nargs="*")
    args = p.parse_args()
    slugs = args.slugs or list(EPISODES)
    if args.review:
        review_batch(slugs)
    else:
        for slug in slugs:
            audit(slug)
