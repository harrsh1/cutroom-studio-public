from datetime import datetime, timezone
import json
import requests
from .episodes import EPISODES, paths
from productions.falling_together.research import normal
from productions.falling_together.audio import build_audio


def main():
    for slug, e in EPISODES.items():
        out, ev, work = paths(slug)
        r = requests.get(e["url"], timeout=30)
        r.raise_for_status()
        r.encoding = "utf-8"
        body = normal(r.text)
        if not all(normal(q) in body for q in e["quotes"]):
            raise RuntimeError(
                "NASA quotation mismatch: "
                + slug
                + " "
                + str([q for q in e["quotes"] if normal(q) not in body])
            )
        r = requests.get(
            "https://archive.org/advancedsearch.php",
            params={
                "q": "collection:nasa AND mediatype:movies AND " + e["query"],
                "sort[]": "week desc",
                "fl[]": "identifier,title,week,downloads",
                "rows": 5,
                "output": "json",
            },
            timeout=30,
        )
        r.raise_for_status()
        rank = r.json()["response"]
        research = {
            "utc": datetime.now(timezone.utc).isoformat(),
            "rank_query": r.url,
            "matching_records": rank["numFound"],
            "ranked_by": "Internet Archive weekly downloads; not Instagram engagement or a viral forecast.",
            "records": rank["docs"],
            "fact_source": e["url"],
            "verified_excerpts": e["quotes"],
            "claims": e["claims"],
            "creative_format": e["format"],
            "hypothesis": e["experiment"],
        }
        (ev / "research.json").write_text(json.dumps(research, indent=2, ensure_ascii=False), encoding="utf8")
        (out / "caption.txt").write_text(e["caption"] + "\n\n" + " ".join(e["tags"]) + "\n", encoding="utf8")
        build_audio(e["scenes"], work, ev, out / "subtitles.srt", e["notes"], e["beat"])
        print("Prepared", slug, flush=True)


if __name__ == "__main__":
    main()
