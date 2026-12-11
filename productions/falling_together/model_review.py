import json
from datetime import datetime, timezone
from backend.app.integrations.ai import AI
from backend.app.config import settings
from backend.app.schemas import Review
from video_engine.media import proxy, duration
from .brief import EVID, WORK, CLAIMS
from .verify import sha, CUT


def main():
    if settings().media_backend != "local":
        raise RuntimeError("This review is local-only")
    started = datetime.now(timezone.utc)
    reviewer = AI()
    result = reviewer.watch(
        "qa:10",
        proxy(CUT, WORK / "review-proxy.mp4"),
        "Judge this short educational animation as a final audiovisual editor. Inspect what you can see and hear: "
        "speech intelligibility, subtitle readability, whether the diagrams and voice tell the same story, "
        "and whether the final beat answers the opening question. Cite a specific observed shot and spoken idea "
        "with a timestamp. Give a correction if the file needs one.",
        {"verified_science": CLAIMS},
        Review,
    )
    if result.timestamp_s > duration(CUT) + 0.1:
        raise ValueError("Review timestamp outside the video")
    evidence = {
        "sha256": sha(CUT),
        "reviewer": "Local Gemma 4 E2B / llama.cpp: sampled frames and contiguous decoded audio",
        "started": started.isoformat(),
        "finished": datetime.now(timezone.utc).isoformat(),
        "review": result.model_dump(),
    }
    (EVID / "multimodal-review.json").write_text(
        json.dumps(evidence, indent=2, ensure_ascii=False), encoding="utf8"
    )
    print(json.dumps(evidence, indent=2, ensure_ascii=True))


if __name__ == "__main__":
    main()
