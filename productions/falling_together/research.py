import html
import io
import json
import re
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from urllib.parse import quote

import requests
from PIL import Image, ImageDraw
from .brief import CLAIMS, EVID, WORK, directories, NASA, SPACEPLACE


def normal(s):
    text = " ".join(html.unescape(re.sub("<[^>]+>", " ", s)).replace("’", "'").replace("\xa0", " ").split())
    return re.sub(r"\s+([,.;:!?])", r"\1", text)


def main():
    directories()
    time = datetime.now(timezone.utc).isoformat()
    url = "https://archive.org/advancedsearch.php"
    r = requests.get(
        url,
        params=[
            ("q", "collection:nasa AND mediatype:movies"),
            ("sort[]", "downloads desc"),
            ("fl[]", "identifier,title,downloads,week"),
            ("rows", 10),
            ("output", "json"),
        ],
        timeout=30,
    )
    r.raise_for_status()
    ranking = r.json()["response"]
    rows = [
        {**v, "rank": i + 1, "url": "https://archive.org/details/" + v["identifier"]}
        for i, v in enumerate(ranking["docs"])
    ]
    ids = ["MSFC-0601215", "NasaSciFiles-TheScientificMethod", "NasaKsnn-SpaceFlightPhysicalChanges"]
    samples = []
    for id in ids:
        meta = requests.get("https://archive.org/metadata/" + id, timeout=25)
        meta.raise_for_status()
        meta = meta.json()
        thumbs = sorted(
            f["name"] for f in meta["files"] if ".thumbs/" in f["name"] and f["name"].endswith(".jpg")
        )
        subset = [thumbs[0], thumbs[1], thumbs[len(thumbs) // 2]]
        samples.append(
            {
                "id": id,
                "title": meta["metadata"]["title"],
                "description": normal(meta["metadata"]["description"]),
                "sampled_frames": ["https://archive.org/download/" + id + "/" + quote(t) for t in subset],
            }
        )

    def frame(url):
        res = requests.get(url, timeout=30)
        res.raise_for_status()
        with Image.open(io.BytesIO(res.content)) as im:
            im.thumbnail((260, 160))
            return im.convert("RGB")

    sheet = Image.new("RGB", (810, 3 * 197), "#1b2532")
    d = ImageDraw.Draw(sheet)
    with ThreadPoolExecutor(6) as pool:
        images = list(pool.map(frame, [url for s in samples for url in s["sampled_frames"]]))
    for n, s in enumerate(samples):
        d.text((5, n * 197 + 3), s["title"][:115], fill="white")
        for i, img in enumerate(images[n * 3 : n * 3 + 3]):
            sheet.paste(img, (270 * i + (270 - img.width) // 2, n * 197 + 28))
    sheet.save(WORK / "reference-study.jpg")
    sources = {}
    for u in (NASA, SPACEPLACE):
        page = requests.get(u, timeout=30)
        page.raise_for_status()
        sources[u] = normal(page.text)
    for c in CLAIMS:
        if normal(c["quote"]) not in sources[c["url"]]:
            raise RuntimeError("Source no longer supports the saved quotation: " + c["statement"])
    record = {
        "observed_utc": time,
        "source_query": r.url,
        "matched_items": ranking["numFound"],
        "metric": "Internet Archive lifetime downloads, not Instagram views, unique viewers or retention",
        "top_ten": rows,
        "reviewed_samples": samples,
        "verified_claims": CLAIMS,
        "observed_visual_patterns": [
            "ISS water-film sample: the centered wire loop remains identifiable while tracer patterns emerge against black.",
            "Scientific Method sample: a presenter and children are followed by an on-screen 'observation' label.",
            "Space Flight Physical Changes sample: presenters are followed by a spine diagram with a pair of directional arrows.",
        ],
        "creative_hypothesis": "A single visible experiment with one familiar object can introduce the orbital explanation. No causal performance claim.",
        "reference_use": "Study only; no borrowed video, audio, artwork or narration is included in the export.",
    }
    (EVID / "research.json").write_text(json.dumps(record, indent=2, ensure_ascii=False), encoding="utf-8")
    print(
        "Verified",
        len(rows),
        "ranked records,",
        len(images),
        "sample frames and",
        len(CLAIMS),
        "source quotations.",
    )


if __name__ == "__main__":
    main()
