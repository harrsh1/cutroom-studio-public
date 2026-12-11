from statistics import median
from sqlalchemy import select
from video_engine.media import check_upload, cuts, proxy
from .. import models as m
from ..evidence import write
from ..schemas import StyleReading


def analyze(ai, path, work):
    info = check_upload(path)
    v = next(x for x in info["streams"] if x["codec_type"] == "video")
    times = cuts(path)
    seconds = float(info["format"]["duration"])
    style = ai.watch(
        "reference",
        proxy(path, work / "reference.mp4"),
        "Describe reusable editing characteristics only. Mark absent elements explicitly. Estimate hook duration or use null.",
        {},
        StyleReading,
    )
    return {
        **style.model_dump(),
        "width": v["width"],
        "height": v["height"],
        "aspect_ratio": v["width"] / v["height"],
        "transition_times": times,
        "average_shot_seconds": seconds / (len(times) + 1),
        "duration": seconds,
    }


def version(s, account, ref, reading):
    s.scalar(select(m.Account).where(m.Account.id == account.id).with_for_update())
    write(s, m.Analysis, account.id, reading, key=ref.id, reference_id=ref.id)
    readings = list(
        s.scalars(
            select(m.Analysis)
            .where(m.Analysis.account_id == account.id)
            .order_by(m.Analysis.created_at.desc())
            .limit(12)
        )
    )
    last = (
        s.scalar(
            select(m.Style.version)
            .where(m.Style.account_id == account.id)
            .order_by(m.Style.version.desc())
            .limit(1)
        )
        or 0
    )
    style = {
        "reference_ids": [x.reference_id for x in readings],
        "median_shot_seconds": median(x.payload["average_shot_seconds"] for x in readings),
        "characteristics": [{k: x.payload[k] for k in StyleReading.model_fields} for x in readings],
    }
    return write(s, m.Style, account.id, style, key=str(last + 1), version=last + 1)
