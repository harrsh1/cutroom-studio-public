from collections import Counter
import re
from datetime import timedelta
import feedparser
import httpx
from pydantic import Field
from ..config import settings
from ..db import now
from ..schemas import Research, Schema, Source


class Patterns(Schema):
    patterns: list[str] = Field(min_length=1)
    saturation: str


def discussions(niche):
    """Public HN discussion signals, explicitly distinct from Instagram engagement."""
    observed = now()
    response = httpx.get(
        "https://hn.algolia.com/api/v1/search",
        params={
            "query": niche,
            "tags": "story",
            "hitsPerPage": 12,
            "numericFilters": f"created_at_i>{int((observed - timedelta(days=30)).timestamp())}",
        },
        timeout=20,
    )
    response.raise_for_status()
    return [
        {
            "source": "Hacker News",
            "url": "https://news.ycombinator.com/item?id=" + str(hit["objectID"]),
            "headline": hit["title"],
            "points": hit.get("points"),
            "comments": hit.get("num_comments"),
            "published": hit.get("created_at"),
            "observed_at": observed.isoformat(),
        }
        for hit in response.json()["hits"]
        if hit.get("objectID") and hit.get("title")
    ]


def research(ai, niche, prior):
    url = settings().research_feed
    with httpx.stream("GET", url, timeout=25, follow_redirects=True) as r:
        r.raise_for_status()
        raw = bytearray()
        for part in r.iter_bytes():
            raw.extend(part)
            if len(raw) > 4_000_000:
                raise ValueError("Research feed too large")
    entries = feedparser.parse(bytes(raw)).entries
    sources = [
        Source(
            title=e.title,
            url=e.link,
            excerpt=re.sub(r"<[^>]+>", " ", e.get("summary", ""))[:2000],
            observed_at=now().isoformat(),
            published=e.get("published"),
        )
        for e in entries[:20]
        if e.get("title") and e.get("link", "").startswith("https://") and e.get("summary")
    ]
    if not sources:
        raise ValueError("Permitted feed contains no attributable material")
    signals = Counter(w for e in sources for w in set(re.findall(r"\b[a-z]{5,}\b", e.title.lower())))
    public = []
    evidence = "The RSS feed provides no engagement metrics."
    if settings().public_discussion_signals:
        try:
            public = discussions(niche)
            evidence += f" Retrieved {len(public)} recent public HN discussions. Points and comments apply only to those discussions."
        except (httpx.HTTPError, ValueError, KeyError):
            evidence += " Public HN signals were unavailable at research time."
    patterns = ai.structured(
        "research",
        "Identify niche-relevant emerging topics and recurring hooks. Compare recent timestamps and observed public discussion signals, assess repetition only within this sample. Do not infer Instagram popularity from other platforms or feed position.",
        {
            "niche": niche,
            "sources": [s.model_dump() for s in sources],
            "term_counts": signals,
            "recent_topics": prior,
            "public_signals": public,
        },
        Patterns,
    )
    return Research(
        sources=sources, engagement_evidence=evidence, public_signals=public, **patterns.model_dump()
    )
