from datetime import timezone
from sqlalchemy import func, select
from .. import models as m
from ..agents.qa import fingerprint, passed
from ..db import now

STEPS = "IDLE RESEARCH STRATEGY SCRIPTING ASSET_GENERATION EDITING QA METADATA APPROVAL PUBLISHING VERIFYING ANALYTICS COMPLETED".split()
TERMINAL = {"COMPLETED", "DEAD", "REJECTED", "SKIPPED", "UNCERTAIN"}


def transition(j, target):
    allowed = set()
    if j.state in STEPS[:-1]:
        allowed.add(STEPS[STEPS.index(j.state) + 1])
    if j.state in {"QA", "METADATA"}:
        allowed.add("STRATEGY")
    if target not in allowed | TERMINAL - {"COMPLETED"}:
        raise ValueError(f"Illegal transition {j.state} to {target}")
    j.state = target
    j.attempts = 0
    j.error = None
    j.next_run = now()


def successes(s, aid):
    return s.scalar(
        select(func.count())
        .select_from(m.Reel)
        .where(m.Reel.account_id == aid, m.Reel.payload["explicit_approval"].as_boolean() == True)
    )


def valid(j):
    p = j.checkpoint
    return (
        passed(p.get("checks", []))
        and p.get("qa_digest")
        and p["qa_digest"] == fingerprint(p["render"], p["metadata"])
    )


def authorized(s, a, j):
    if not valid(j) or a.status != "confirmed" or a.paused:
        return False
    if j.checkpoint.get("approved_digest") == j.checkpoint["qa_digest"]:
        return True
    return a.auto_allowed and successes(s, a.id) >= 5


def utc(dt):
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt
