from datetime import timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from celery import Celery, signals
from sqlalchemy import select
from . import models as m
from .config import settings
from .db import session, now
from .evidence import write
from .harness.locking import exclusive
from .harness.policy import TERMINAL
from .harness.workflow import advance
from .scheduler import buffer
from .agents.analyst import learn, baseline, propose_experiment
from .agents.reference import analyze, version
from .integrations.ai import AI
from .integrations.meta import Meta, MetaError
from .integrations.meta_time import meta_time
from .integrations.storage import download
from .security import token_for, redis
from .monitoring import configure, event

c = settings()
celery = Celery("cutroom", broker=c.redis_url, backend=c.redis_url)
celery.conf.update(
    accept_content=["json"],
    task_serializer="json",
    result_serializer="json",
    timezone=c.timezone,
    task_acks_late=True,
    task_reject_on_worker_lost=True,
    worker_prefetch_multiplier=1,
    task_time_limit=2400,
    broker_transport_options={"visibility_timeout": 3600},
    result_expires=3600,
    beat_schedule={"dispatch": {"task": "studio.tick", "schedule": 15.0}},
)


@signals.worker_process_init.connect
def startup(**kwargs):
    from .db import engine

    engine().dispose(close=False)
    configure()


@celery.task(name="studio.advance", ignore_result=True)
def process(jid):
    advance(jid)
    event("job.wakeup", job_id=jid)


def dispatch(task, identity, queue):
    # Bound duplicate wakeups while waiting for a worker. The database remains
    # authoritative if the broker dies between reservation and delivery.
    label = task.name + ":" + identity
    if redis().set("dispatch:" + label, "1", nx=True, ex=40):
        try:
            task.apply_async(args=[identity], queue=queue)
        except Exception:
            redis().delete("dispatch:" + label)
            raise


@celery.task(name="studio.reference", ignore_result=True)
def reference(rid):
    with exclusive("reference:" + rid) as locked, session() as s:
        if not locked:
            return
        ref = s.get(m.Reference, rid)
        if not ref or ref.payload["status"] != "queued":
            return
        try:
            with TemporaryDirectory() as temp:
                work = Path(temp)
                reading = analyze(AI(), download(ref.payload, work / "source.mp4"), work)
            version(s, s.get(m.Account, ref.account_id), ref, reading)
            ref.payload = {**ref.payload, "status": "analyzed"}
        except Exception as exc:
            s.rollback()
            ref.payload = {**ref.payload, "status": "failed", "error": type(exc).__name__}
        s.commit()


@celery.task(name="studio.observe", ignore_result=True)
def observe(tid):
    with exclusive("observe:" + tid) as locked, session() as s:
        if not locked:
            return
        t = s.get(m.Scheduled, tid)
        if not t or t.done or t.due > now():
            return
        a = s.get(m.Account, t.account_id)
        j = s.get(m.Job, t.job_id)
        if a.status != "confirmed":
            return
        try:
            metrics = Meta().insights(j.media_id, token_for(s, a))
            reel = s.scalar(select(m.Reel).where(m.Reel.job_id == j.id))
            age = (now() - meta_time(reel.payload["published_at"])).total_seconds() / 3600
            comparable = abs(age - t.payload["window"]) <= max(0.25, t.payload["window"] * 0.1)
            write(
                s,
                m.Insight,
                a.id,
                {
                    **metrics,
                    "window": t.payload["window"],
                    "actual_age_hours": age,
                    "comparable": comparable,
                    "baseline": baseline(s, a.id, t.payload["window"], metrics["metrics"])
                    if comparable
                    else {},
                    "hook": j.checkpoint["brief"]["hook"],
                    "layout": j.checkpoint["brief"]["layout"],
                    "observed_at": now().isoformat(),
                    "experiment": j.checkpoint.get("experiment"),
                },
                job=j,
                key=t.key,
            )
            learn(s, a.id, j.checkpoint.get("experiment"), t.payload["window"])
            s.scalar(select(m.Account.id).where(m.Account.id == a.id).with_for_update())
            propose_experiment(s, a)
            t.done = True
        except Exception as exc:
            s.rollback()
            n = t.payload.get("attempts", 0) + 1
            t.payload = {**t.payload, "attempts": n, "error": type(exc).__name__}
            t.due = now() + timedelta(minutes=5 * n)
            t.done = n >= 5
            if isinstance(exc, MetaError) and exc.code in {10, 190, 200}:
                a.status = "reauthorize"
                a.paused = True
        s.commit()


@celery.task(name="studio.tick")
def tick():
    with exclusive("scheduler") as locked, session() as s:
        if not locked:
            return {"dispatched": 0}
        for a in s.scalars(
            select(m.Account).where(m.Account.status == "confirmed", m.Account.paused == False)
        ):
            buffer(s, a)
        s.commit()
        ids = list(
            s.execute(
                select(m.Job.id, m.Job.state)
                .join(m.Account)
                .where(
                    m.Job.state.not_in(TERMINAL),
                    m.Job.next_run <= now(),
                    ((m.Account.paused == False) & (m.Account.status == "confirmed"))
                    | m.Job.state.in_(["VERIFYING", "ANALYTICS"]),
                )
                .order_by(m.Job.slot)
                .limit(64)
            )
        )
        for jid, state in ids:
            with exclusive("job:" + jid) as available:
                if available:
                    dispatch(
                        process,
                        jid,
                        "release"
                        if state in {"APPROVAL", "PUBLISHING", "VERIFYING", "ANALYTICS"}
                        else "production",
                    )
        for tid in s.scalars(
            select(m.Scheduled.id).where(m.Scheduled.done == False, m.Scheduled.due <= now()).limit(32)
        ):
            dispatch(observe, tid, "analysis")
        for rid in s.scalars(
            select(m.Reference.id).where(m.Reference.payload["status"].as_string() == "queued").limit(16)
        ):
            dispatch(reference, rid, "production")
        return {"dispatched": len(ids)}
