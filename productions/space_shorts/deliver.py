"""Deliver three verified MP4s with Instagram captions, covers and a local gallery."""

import html
import json
from datetime import datetime, timezone
from pathlib import Path
import shutil
from PIL import Image
from zipfile import ZipFile, ZIP_DEFLATED, ZIP_STORED
from .episodes import EPISODES, SERIES, paths
from productions.falling_together.verify import sha


def export_one(slug):
    out, ev, work = paths(slug)
    q = json.loads((ev / "qa.json").read_text(encoding="utf8"))
    if (
        len(q["checks"]) != 10
        or {c["stage"] for c in q["checks"]} != set(range(1, 11))
        or not all(c["status"] == "PASS" for c in q["checks"])
        or q["sha256"] != sha(work / "candidate.mp4")
    ):
        raise SystemExit("Release blocked: " + slug)
    final = out / (slug + ".mp4")
    if not final.is_file() or sha(final) != q["sha256"]:
        part = final.with_suffix(".partial")
        shutil.copyfile(work / "candidate.mp4", part)
        if sha(part) != q["sha256"]:
            raise IOError("Export copy failed checksum")
        part.replace(final)
    return q


def main():
    from .qa import frame_at

    ready = {slug: export_one(slug) for slug in EPISODES}
    sheet = Image.new("RGB", (900, 1080), "#121b27")
    cards = []
    notes = [
        "# Three space Reels — posting kit",
        "",
        "All three files are original vertical 1080×1920 H.264/AAC masters with burned-in subtitles. Each completed ten checks. Nothing has been posted.",
        "",
    ]
    manifest = []
    for slug, ep in EPISODES.items():
        q = ready[slug]
        out, ev, work = paths(slug)
        final = out / (slug + ".mp4")
        timeline = json.loads((ev / "timeline.json").read_text(encoding="utf8"))
        beat = {"mars-blue-hour": 1, "moon-chair-test": 2, "venus-clock-race": 4}[slug]
        for j, t in enumerate([0.18, (timeline[beat]["end_frame"] - 8) / 30]):
            im = frame_at(final, t).resize((300, 533), Image.Resampling.LANCZOS)
            sheet.paste(im, (300 * len(manifest), 540 * j))
        entry = {
            "title": ep["title"],
            "file": f"{slug}/{slug}.mp4",
            "actual_seconds": q["duration"],
            "bytes": final.stat().st_size,
            "sha256": q["sha256"],
            "result": "10/10 independent checks passed",
            "sound": "Original score + local Kokoro narration",
            "visuals": "Original procedural motion graphics; no third-party footage",
            "publication": None,
            "caption": f"{slug}/caption.txt",
            "subtitles": f"{slug}/subtitles.srt",
            "cover": f"{slug}/cover.jpg",
            "fact_and_popularity_sources": f"{slug}/evidence/research.json",
            "qa": f"{slug}/evidence/qa.json",
        }
        manifest.append(entry)
        name = html.escape(ep["title"])
        cards.append(f"""<article><video controls preload="none" poster="{slug}/cover.jpg" src="{slug}/{slug}.mp4"></video>
<div class="k">{html.escape(ep["format"])}</div><h2>{name}</h2><p>{q["duration"]:.1f}s · 9:16 · 10/10 QA</p>
<a href="{slug}/{slug}.mp4" download>Save MP4</a> · <a href="{slug}/caption.txt">Caption</a> · <a href="{slug}/evidence/qa.json">QA</a></article>""")
        notes.extend(
            [
                f"## [{ep['title']}]({entry['file']})",
                f"{q['duration']:.1f} seconds · {ep['format']}",
                "",
                ep["caption"],
                "",
                " ".join(ep["tags"]),
                "",
                f"**Test:** {ep['experiment']}",
                f"[Cover]({entry['cover']}) · [Subtitles]({entry['subtitles']}) · [Evidence]({entry['qa']}) · [Science source]({ep['url']})",
                "",
            ]
        )
    sheet.save(SERIES / "preview-sheet.jpg", quality=93)
    notes += [
        "## Suggested first release",
        "Start with Mars: the two-color choice works on mute and resolves in the next beat. "
        "The Moon clip gives viewers an experiment to save; the Venus clip gives them a finish line to watch for. "
        "Compare each against your own account's baseline at the same observation window. Three different topics cannot isolate a hook's causal effect.",
    ]
    (SERIES / "posting-kit.md").write_text("\n".join(notes) + "\n", encoding="utf8")
    (SERIES / "manifest.json").write_text(
        json.dumps({"exported_utc": datetime.now(timezone.utc).isoformat(), "videos": manifest}, indent=2),
        encoding="utf8",
    )
    (SERIES / "index.html").write_text(
        """<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>Three space Reels · Cutroom</title><style>*{box-sizing:border-box}body{margin:0;background:#0e1823;color:#eef3eb;font:16px/1.55 system-ui}
main{max-width:1100px;margin:auto;padding:4vh 4vw}h1,h2{line-height:1.1;letter-spacing:-.04em}h1{font-size:clamp(32px,5vw,58px)}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(230px,1fr));gap:20px}article{padding:15px;background:#1a2934;border-radius:16px}
video{display:block;width:100%;aspect-ratio:9/16;background:#09131c;border-radius:8px}.k{margin-top:14px;color:#d2c494;font-size:12px;text-transform:uppercase}
p{color:#bfc9c8}a{color:#a8e7d0}</style><main><div class="k">CUTROOM · LOCAL RELEASE KIT</div><h1>Three space Reels.</h1>
<p>Original animation, narration and music. Play a cut or download its posting assets.</p><div class="grid">"""
        + "".join(cards)
        + '</div><p><a href="posting-kit.md">Posting notes</a> · <a href="manifest.json">File integrity</a></p></main></html>',
        encoding="utf8",
    )
    bundle = SERIES.parent / "space-shorts-posting-kit.zip"
    with ZipFile(bundle.with_suffix(".partial"), "w", ZIP_DEFLATED) as z:
        for f in sorted(SERIES.rglob("*")):
            if f.is_file():
                z.write(
                    f,
                    Path("space-shorts") / f.relative_to(SERIES),
                    ZIP_STORED if f.suffix in {".mp4", ".jpg"} else ZIP_DEFLATED,
                )
    with ZipFile(bundle.with_suffix(".partial")) as z:
        if z.testzip() is not None:
            raise IOError("ZIP verification failed")
    bundle.with_suffix(".partial").replace(bundle)
    print("Verified release kit:", bundle.resolve())


if __name__ == "__main__":
    main()
