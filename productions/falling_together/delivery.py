"""Write a human-readable delivery note and provenance for the verified local file."""

from datetime import datetime, timezone
import json
from pathlib import Path
from .brief import OUT, EVID, WORK, TITLE
from .verify import sha


def main():
    report = json.loads((EVID / "qa.json").read_text(encoding="utf8"))
    master = OUT / "falling-together.mp4"
    if report["passed"] != 10 or len(report["checks"]) != 10 or sha(master) != report["sha256"]:
        raise RuntimeError("Delivery requires the verified master and all ten passing inspections")
    research = json.loads((EVID / "research.json").read_text(encoding="utf8"))
    manifest = {
        "produced_utc": datetime.now(timezone.utc).isoformat(),
        "master": {"file": master.name, "bytes": master.stat().st_size, "sha256": sha(master)},
        "original_visuals": {
            "method": "Original Pillow vector motion graphics; FFmpeg H.264 encode.",
            "source": "productions/falling_together/render.py",
            "source_sha256": sha(Path(__file__).with_name("render.py")),
        },
        "narration": {
            "engine": "Local Kokoro-82M v1.0",
            "voice": "af_heart",
            "source": "https://huggingface.co/hexgrad/Kokoro-82M",
            "model_license": "Apache-2.0",
            "mix_input_sha256": sha(WORK / "narration.wav"),
        },
        "music": {
            "method": "Original additive synthesizer score and generated transition accents",
            "input_sha256": sha(WORK / "bed.wav"),
        },
        "editorial_sources": "evidence/research.json",
        "external_footage_in_export": False,
        "instagram_publication_attempted": False,
        "sidecars": {
            f.name: sha(f)
            for f in [
                OUT / "cover.jpg",
                OUT / "falling-together.srt",
                OUT / "caption.txt",
                EVID / "qa.json",
                EVID / "multimodal-review.json",
            ]
        },
    }
    (EVID / "manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf8")
    text = f"""# {TITLE}

[Play the local Reel](falling-together.mp4) · [Cover](cover.jpg) · [Subtitles](falling-together.srt) · [Caption](caption.txt)

An original 28-second science short about why a released pencil appears to float on the International Space Station.
Five animated plates, 1080 × 1920 at 30 fps, locally synthesized Kokoro narration, and an original music bed.

## Research

The public Internet Archive NASA collection returned **{research["matched_items"]:,}** records classified as movies.
The ranking is by **lifetime downloads** as observed at {research["observed_utc"]}. These figures are not Instagram views or a measure of retention.
The leading ISS water-film demonstration had **{research["top_ten"][0]["downloads"]:,} downloads** at that time.
Sampled frames from three of the top five suggested a practical format: keep one experiment in view and add labels and arrows when the explanation changes.
The pencil illustration, narration, motion and soundtrack were created for this Reel; no reference footage was reused.

## Verification

| Stage | Result |
|---|---|
"""
    text += "".join(f"| {r['stage']}. {r['name']} | {r['status']} |\n" for r in report["checks"])
    text += "\n[QA measurements](evidence/qa.json) · [Ranked videos and NASA fact sources](evidence/research.json) · [Independent audiovisual review](evidence/multimodal-review.json) · [Decoded filmstrip](evidence/final-filmstrip.jpg) · [Asset manifest](evidence/manifest.json)\n\n"
    text += f"Verified file SHA-256: `{report['sha256']}`. Saved locally only.\n"
    (OUT / "README.md").write_text(text, encoding="utf8")


if __name__ == "__main__":
    main()
