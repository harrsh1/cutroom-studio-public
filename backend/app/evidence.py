import uuid
from sqlalchemy import select
from . import models as m


def write(s, cls, aid, payload, *, job=None, key=None, **extra):
    obj = cls(
        account_id=aid, job_id=job.id if job else None, key=key or str(uuid.uuid4()), payload=payload, **extra
    )
    s.add(obj)
    s.flush()
    return obj


def latest(s, cls, aid):
    return s.scalar(select(cls).where(cls.account_id == aid).order_by(cls.created_at.desc()).limit(1))


def audit(s, account, actor, action, **details):
    write(s, m.Audit, account.id, {"actor": actor, "action": action, **details})
