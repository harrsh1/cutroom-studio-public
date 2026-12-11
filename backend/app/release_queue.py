"""Stage previously verified local masters into the normal release/approval machinery."""

import hashlib
import hmac
import json
from datetime import timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
import shutil

from sqlalchemy import select
from . import models as m
from .agents.qa import fingerprint, passed
from .config import settings
from .db import now
from .evidence import audit, write
from .integrations.storage import digest, store
from .release_catalog import CATALOG
from .scheduler import slots, set_queue_only
from .schemas import Metadata


class QueueConflict(ValueError):
    pass


def _file(root, name):
    path = (root / name).resolve()
    if not path.is_relative_to(root) or not path.is_file():
        raise QueueConflict("Verified export files are missing from EXPORT_ROOT")
    return path


def _text(path, expected):
    if path.stat().st_size > 2_000_000:
        raise QueueConflict("Export evidence is unexpectedly large")
    value = path.read_text(encoding="utf-8")
    if hashlib.sha256(value.encode()).hexdigest() != expected:
        raise QueueConflict("Caption or QA receipt changed after verification")
    return value


def inspect_release(release):
    root = settings().export_root.resolve()
    name = Path(release.folder)
    path = _file(root, name / (release.slug + ".mp4"))
    if path.stat().st_size > 300_000_000 or digest(path) != release.video:
        raise QueueConflict("Master video does not match the verified export")
    cap = _text(_file(root, name / "caption.txt"), release.caption).rstrip()
    report = json.loads(_text(_file(root, name / "evidence" / "qa.json"), release.qa))
    if (
        report.get("sha256") != release.video
        or not passed(report.get("checks", []))
        or report.get("passed") != 10
    ):
        raise QueueConflict("Ten passing checks bound to this master are required")
    caption, tags = cap.rsplit("\n\n", 1)
    metadata = Metadata(
        caption=caption,
        hashtags=tags.split(),
        keywords=[s[1:] for s in tags.split()],
        opening_text=release.title,
        cta="",
        pinned_comment=None,
    ).model_dump()
    if cap != metadata["caption"] + "\n\n" + " ".join(metadata["hashtags"]):
        raise QueueConflict("Publishing text would differ from the reviewed caption")
    checks = [
        {
            **c,
            "evidence": c["evidence"]
            if isinstance(c["evidence"], str)
            else json.dumps(c["evidence"], ensure_ascii=False, sort_keys=True),
        }
        for c in report["checks"]
    ]
    return path, metadata, checks


def library():
    items = []
    for release in CATALOG.values():
        try:
            inspect_release(release)
            ready = True
        except (ValueError, OSError, KeyError):
            ready = False
        items.append({"slug": release.slug, "title": release.title, "ready": ready})
    return items


def plan(s, a, ids, queue_only_mode, at=None):
    if a.status != "confirmed":
        raise QueueConflict("Confirm the Instagram account first")
    if not ids or len(ids) > len(CATALOG) or len(set(ids)) != len(ids) or set(ids) - CATALOG.keys():
        raise ValueError("Choose distinct releases from the verified library")
    c = settings()
    at = at or now()
    occupied = set(s.scalars(select(m.Job.slot).where(m.Job.account_id == a.id, m.Job.slot >= at)))
    available = iter(
        t
        for t in slots(at + timedelta(minutes=10), c.interval_hours, len(occupied) + len(ids), c.timezone)
        if t not in occupied
    )
    items = []
    for slug in ids:
        release = CATALOG[slug]
        existing = s.scalar(
            select(m.Job)
            .join(m.Render, m.Render.job_id == m.Job.id)
            .where(
                m.Job.account_id == a.id,
                m.Render.account_id == a.id,
                m.Render.payload["sha256"].as_string() == release.video,
            )
            .order_by(m.Job.created_at)
            .limit(1)
        )
        slot = (existing.slot if existing else next(available)).astimezone(timezone.utc).isoformat()
        items.append(
            {
                "slug": slug,
                "title": release.title,
                "slot": slot,
                "job_id": existing.id if existing else None,
                "state": existing.state if existing else None,
            }
        )
    # Exclude job IDs/status: repeating an already committed request stays idempotent.
    material = json.dumps([a.id, queue_only_mode, [(r["slug"], r["slot"]) for r in items]])
    return {
        "account": a.username,
        "account_id": a.id,
        "timezone": c.timezone,
        "items": items,
        "plan_id": hashlib.sha256(material.encode()).hexdigest(),
    }


def stage(s, a, actor, ids, expected, queue_only_mode):
    """Account row must be locked by the authenticated caller. One atomic SQL transaction."""
    planned = plan(s, a, ids, queue_only_mode)
    if not hmac.compare_digest(expected, planned["plan_id"]):
        raise QueueConflict("Publishing slots changed; preview the schedule again")
    from datetime import datetime

    created = 0
    for row in planned["items"]:
        if row["job_id"]:
            continue
        release = CATALOG[row["slug"]]
        path, metadata, checks = inspect_release(release)
        with TemporaryDirectory() as temp:
            frozen = Path(temp) / "master.mp4"
            shutil.copyfile(path, frozen)
            if digest(frozen) != release.video:
                raise QueueConflict("Export changed while staging")
            render = store(a.id, frozen, "video/mp4")
        if render["sha256"] != release.video:
            raise QueueConflict("Object store master mismatch")
        seal = fingerprint(render, metadata)
        receipt = {"slug": release.slug, "qa_receipt_sha256": release.qa, "caption_sha256": release.caption}
        brief = {"topic": release.title, "hook": release.title, "layout": release.treatment}
        j = m.Job(
            account_id=a.id,
            slot=datetime.fromisoformat(row["slot"]),
            state="APPROVAL",
            checkpoint={
                "render": render,
                "metadata": metadata,
                "checks": checks,
                "qa_digest": seal,
                "brief": brief,
                "ready_at": now().isoformat(),
                "imported_release": receipt,
            },
        )
        s.add(j)
        s.flush()
        write(s, m.Render, a.id, render, job=j, key="verified-export:" + release.video)
        qa = write(s, m.QA, a.id, {"passed": True, "digest": seal, "revision": 1, "source": receipt}, job=j)
        for check in checks:
            write(s, m.Check, a.id, check, job=j, qa_id=qa.id)
        write(s, m.Brief, a.id, brief, job=j)
        write(s, m.Caption, a.id, metadata, job=j)
        write(s, m.Hashtag, a.id, {"tags": metadata["hashtags"]}, job=j)
        write(s, m.Approval, a.id, {"status": "requested", "digest": seal}, job=j)
        write(s, m.Run, a.id, {"from": "VERIFIED_LOCAL_EXPORT", "to": "APPROVAL", "source": receipt}, job=j)
        audit(s, a, actor, "export.staged", job_id=j.id, slot=row["slot"], **receipt)
        row.update(job_id=j.id, state=j.state)
        created += 1
    if created:
        set_queue_only(s, a, queue_only_mode)
        audit(s, a, actor, "production.mode", queue_only=queue_only_mode)
    s.commit()
    return {**planned, "created": created}
