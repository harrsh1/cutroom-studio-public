from datetime import datetime, timedelta
from sqlalchemy import select
from .. import models as m
from ..config import settings
from ..db import now
from ..evidence import write
from ..integrations.meta import Meta
from ..integrations.public_url import public_https
from ..integrations.storage import verified_url
from ..security import token_for
from .policy import authorized, transition, utc


def publish(s, a, j, meta=None):
    # Lock the account across final eligibility check. Refresh stale ORM identity.
    a = s.scalar(
        select(m.Account)
        .where(m.Account.id == a.id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    if j.publish_intent:
        transition(j, "VERIFYING" if j.media_id else "UNCERTAIN")
        return
    due = utc(j.slot)
    start = due if not j.checkpoint.get("manual_due") else datetime.fromisoformat(j.checkpoint["manual_due"])
    if now() > start + timedelta(minutes=6):
        transition(j, "SKIPPED")
        return
    if not authorized(s, a, j):
        if not a.paused and a.status == "confirmed" and not j.container_id:
            j.state = "APPROVAL"
        j.next_run = now() + timedelta(seconds=15)
        return
    if not j.checkpoint.get("manual_due") and now() < due:
        j.next_run = due
        return
    meta = meta or Meta()
    token = token_for(s, a, meta)
    if not j.container_id:
        if not meta.quota(a.remote_id, token):
            transition(j, "SKIPPED")
            return
        p = j.checkpoint
        url = verified_url(p["render"])
        if settings().environment != "test" and not public_https(url):
            raise ValueError("Meta needs a publicly reachable HTTPS object URL")
        cap = p["metadata"]
        j.container_id = meta.container(
            a.remote_id, token, url, cap["caption"] + "\n\n" + " ".join(cap["hashtags"])
        )
        j.next_run = now() + timedelta(minutes=1)
        return
    status = meta.status(j.container_id, token)
    if status == "IN_PROGRESS":
        polls = j.checkpoint.get("polls", 0) + 1
        j.checkpoint = {**j.checkpoint, "polls": polls}
        if polls >= 5:
            transition(j, "SKIPPED")
        else:
            j.next_run = now() + timedelta(minutes=1)
        return
    if status != "FINISHED":
        transition(j, "UNCERTAIN" if status == "PUBLISHED" else "SKIPPED")
        return
    j.publish_intent = True
    write(
        s,
        m.Execution,
        a.id,
        {"operation": "media_publish", "status": "intent", "container_id": j.container_id},
        job=j,
        key=f"publish:{j.id}",
    )
    s.commit()  # One-way fence BEFORE external side effect.
    a = s.scalar(
        select(m.Account)
        .where(m.Account.id == a.id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    if not authorized(s, a, j):
        transition(j, "SKIPPED")
        return
    try:
        j.media_id = meta.publish(a.remote_id, j.container_id, token)
    except Exception:
        transition(j, "UNCERTAIN")
        j.error = "Publish response uncertain. Reconcile with Instagram; do not resend."
        write(
            s,
            m.Execution,
            a.id,
            {"operation": "media_publish", "status": "uncertain", "container_id": j.container_id},
            job=j,
        )
        return
    write(
        s,
        m.Execution,
        a.id,
        {"operation": "media_publish", "status": "response_received", "media_id": j.media_id},
        job=j,
    )
    transition(j, "VERIFYING")


def verify(s, a, j, meta=None):
    meta = meta or Meta()
    data = meta.verify(j.media_id, token_for(s, a, meta))
    if (
        str(data.get("id")) != j.media_id
        or str(data.get("owner", {}).get("id")) != a.remote_id
        or data.get("media_product_type") != "REELS"
    ):
        raise ValueError("Published Reel identity not verified")
    write(
        s,
        m.Reel,
        a.id,
        {
            "permalink": data["permalink"],
            "published_at": data["timestamp"],
            "media_id": j.media_id,
            "explicit_approval": j.checkpoint.get("approved_digest") == j.checkpoint["qa_digest"],
        },
        job=j,
        key=j.id,
        remote_id=j.media_id,
    )
    transition(j, "ANALYTICS")
