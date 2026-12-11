from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo
from sqlalchemy import select
from ..app import models as m
from .config import settings
from .db import now


def slots(at, interval, count, zone):
    tz = ZoneInfo(zone)
    anchor = datetime(2020, 1, 1, tzinfo=tz).astimezone(timezone.utc)
    span = timedelta(hours=interval)
    first = anchor + ((at - anchor) // span + 1) * span
    return [first + i * span for i in range(count)]


def buffer(s, a):
    a = s.scalar(
        select(m.Account)
        .where(m.Account.id == a.id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    if not a or a.paused or a.status != "confirmed" or queue_only(s, a.id):
        return
    c = settings()
    targets = slots(now(), c.interval_hours, c.buffer_slots, c.timezone)
    existing = set(s.scalars(select(m.Job.slot).where(m.Job.account_id == a.id, m.Job.slot.in_(targets))))
    for t in targets:
        if t not in existing:
            s.add(m.Job(account_id=a.id, slot=t))


def queue_only(s, aid):
    value = s.scalar(
        select(m.Setting.payload).where(m.Setting.account_id == aid, m.Setting.key == "production-mode")
    )
    return bool(value and value.get("queue_only"))


def set_queue_only(s, a, enabled):
    # Callers lock the account first so concurrent scheduler ticks see a consistent mode.
    row = s.scalar(select(m.Setting).where(m.Setting.account_id == a.id, m.Setting.key == "production-mode"))
    if row:
        row.payload = {"queue_only": enabled}
    else:
        s.add(m.Setting(account_id=a.id, key="production-mode", payload={"queue_only": enabled}))
