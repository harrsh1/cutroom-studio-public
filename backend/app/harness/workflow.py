from datetime import timedelta
from contextlib import nullcontext
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import TypedDict
from uuid import UUID
from langgraph.graph import StateGraph, START, END
from opentelemetry import trace
from sqlalchemy import func, select
from .. import models as m
from ..db import session, now
from ..config import settings
from ..evidence import write, latest
from ..scheduler import queue_only
from ..integrations.meta_time import meta_time
from ..agents import research, strategy, scripting, assets, editing, qa, metadata
from ..integrations.ai import AI, ProviderFailure
from ..integrations.meta import MetaError
from ..integrations.storage import download, store
from video_engine.media import ff
from .locking import exclusive
from .policy import STEPS, TERMINAL, transition, authorized, utc
from .publishing import publish, verify

TOOLS = {
    "RESEARCH": {"research"},
    "STRATEGY": {"strategy", "embedding"},
    "SCRIPTING": {"script", "factcheck"},
    "ASSET_GENERATION": {"image", "video", "voice"},
    "QA": {"metadata", "whisper", *(f"qa:{n}" for n in [2, 3, 4, 5, 7, 9, 10])},
}


def allowed(stage, tool):
    if tool not in TOOLS.get(stage, set()):
        raise PermissionError("Tool not registered for this agent")


def metered(j):
    def reserve(name):
        allowed(j.state, name)
        with session() as log:
            count = log.scalar(
                select(func.count()).select_from(m.Execution).where(m.Execution.job_id == j.id)
            )
            if count >= settings().max_provider_calls:
                raise ValueError("Job provider-call budget exhausted")
            receipt = write(
                log,
                m.Execution,
                j.account_id,
                {"agent": j.state, "operation": name, "status": "requested", "revision": j.revision},
                job=j,
            )
            log.commit()

        def finish(status, seconds, error):
            with session() as ledger:
                record = ledger.get(m.Execution, receipt.id)
                record.payload = {
                    **record.payload,
                    "status": status,
                    "seconds": round(seconds, 3),
                    "error_type": error,
                }
                ledger.commit()

        return finish

    return AI(reserve)


def put(j, **items):
    j.checkpoint = {**j.checkpoint, **items}


class GraphInput(TypedDict):
    state: str


def step(s, a, j, work, ai, meta=None):
    p = j.checkpoint

    def save(cls, data, **extra):
        return write(s, cls, a.id, data, job=j, **extra)

    def past(cls, limit=8):
        return [
            r.payload
            for r in s.scalars(
                select(cls).where(cls.account_id == a.id).order_by(cls.created_at.desc()).limit(limit)
            )
        ]

    if j.state == "IDLE":
        pass
    elif j.state == "RESEARCH":
        data = research.research(ai, a.niche, [x["topic"] for x in past(m.Idea)]).model_dump()
        save(m.Trend, data)
        put(j, research=data)
    elif j.state == "STRATEGY":
        style = latest(s, m.Style, a.id)
        exp = latest(s, m.Experiment, a.id)
        arm = None
        if exp and exp.payload.get("active", True):
            arm = {"id": exp.id, "arm": "A" if UUID(j.id).int % 2 else "B", **exp.payload}
        topics = [x["topic"] for x in past(m.Idea)]
        vec = ai.embedding(a.niche + " " + p["research"]["sources"][0]["title"])
        near = s.scalars(
            select(m.Idea)
            .where(m.Idea.account_id == a.id, m.Idea.embedding.is_not(None))
            .order_by(m.Idea.embedding.cosine_distance(vec))
            .limit(5)
        )
        data = strategy.strategy(
            ai,
            {
                "niche": a.niche,
                "research": p["research"],
                "style": style.payload if style else {},
                "avoid_previous_topics": list(dict.fromkeys(topics + [r.payload["topic"] for r in near])),
                "experiment": arm,
                "learning": past(m.Learning, 3),
                "account_baselines": [r["baseline"] for r in past(m.Insight, 8) if r.get("baseline")],
                "corrections": p.get("corrections", []),
                "target_seconds": settings().duration,
            },
        ).model_dump()
        save(m.Brief, data)
        save(
            m.Idea,
            {"topic": data["topic"], "approaches": data["approaches"]},
            embedding=ai.embedding(data["topic"]),
        )
        put(j, brief=data, style_version=style.version if style else None, experiment=arm)
    elif j.state == "SCRIPTING":
        result, review = scripting.script(
            ai, {"creative_brief": p["brief"], "research": p["research"], "duration": settings().duration}
        )
        save(m.Script, {**result.model_dump(), "fact_review": review.model_dump()})
        put(j, script=result.model_dump())
    elif j.state == "ASSET_GENERATION":
        prior = p.get("asset_cache", {})

        def persist(key, item):
            asset = save(m.Asset, item, key=f"{j.id}:{j.revision}:{key}")
            save(m.License, {"rights": item["rights"], "origin": item["origin"]}, asset_id=asset.id)
            put(j, asset_cache={**j.checkpoint.get("asset_cache", {}), key: item})
            s.commit()

        out = assets.produce(ai, a.id, p["script"], p["brief"], work, UUID(j.id).int % 2**32, persist, prior)
        put(j, assets=out)
    elif j.state == "EDITING":
        timeline = editing.manifest(p["brief"], p["script"], p["assets"])
        save(m.Manifest, timeline.model_dump())
        master = editing.edit(timeline, work)
        out = store(a.id, master, "video/mp4")
        save(m.Render, out)
        put(j, render=out, timeline=timeline.model_dump())
    elif j.state == "QA":
        master = download(p["render"], work / "master.mp4")
        ff(["-i", master, "-vn", "-ar", "16000", "-ac", "1", work / "speech.mp3"])
        transcript = ai.transcribe(work / "speech.mp3")
        # Stage 9 inspects a real candidate; METADATA seals that exact candidate.
        candidate = metadata.metadata(ai, transcript, p["brief"]).model_dump()
        checks = qa.inspect(
            ai,
            master,
            work,
            {k: p[k] for k in ("script", "brief", "research", "timeline")}
            | {"transcript": transcript, "metadata": candidate},
        )
        digest = qa.fingerprint(p["render"], candidate)
        record = save(m.QA, {"digest": digest, "passed": qa.passed(checks), "revision": j.revision})
        for check in checks:
            save(m.Check, check, qa_id=record.id)
        put(j, transcript=transcript, metadata=candidate, qa_digest=digest, checks=checks)
        if not qa.passed(checks):
            fixes = [x["name"] + ": " + x["correction"] for x in checks if x["status"] != "PASS"]
            put(j, corrections=fixes, approved_digest=None, asset_cache={})
            if j.revision >= 3:
                transition(j, "DEAD")
                j.error = "QA blocked after three production revisions"
            else:
                j.revision += 1
                transition(j, "STRATEGY")
            return
    elif j.state == "METADATA":
        save(m.Caption, p["metadata"])
        save(m.Hashtag, {"tags": p["metadata"]["hashtags"]})
        save(m.Approval, {"status": "requested", "digest": p["qa_digest"]})
        put(j, ready_at=now().isoformat())
    elif j.state == "APPROVAL":
        if not authorized(s, a, j):
            j.next_run = min(utc(j.slot), now() + timedelta(minutes=1))
            return
    elif j.state == "PUBLISHING":
        publish(s, a, j, meta)
        return
    elif j.state == "VERIFYING":
        verify(s, a, j, meta)
        return
    elif j.state == "ANALYTICS":
        reel = s.scalar(select(m.Reel).where(m.Reel.job_id == j.id))
        if reel is None:
            raise ValueError("Analytics requires a verified publication")
        published = meta_time(reel.payload["published_at"])
        for h in set(settings().observation_hours):
            save(
                m.Scheduled,
                {"window": h, "attempts": 0},
                key=f"{j.id}:{h}",
                due=published + timedelta(hours=h),
            )
    transition(j, STEPS[STEPS.index(j.state) + 1])
    if j.state == "PUBLISHING":
        j.next_run = now() if j.checkpoint.get("manual_due") else j.slot


def graph_step(s, a, j, work, ai, meta=None):
    g = StateGraph(GraphInput)

    def run(state):
        step(s, a, j, work, ai, meta)
        return {"state": j.state}

    for stage in STEPS[:-1]:
        g.add_node(stage, run)
        g.add_edge(stage, END)
    g.add_conditional_edges(START, lambda state: state["state"], {x: x for x in STEPS[:-1]})
    g.compile().invoke({"state": j.state})


def advance(job_id):
    with exclusive("job:" + job_id) as acquired, session() as s:
        if not acquired:
            return
        j = s.get(m.Job, job_id)
        if not j or j.state in TERMINAL or utc(j.next_run) > now():
            return
        a = s.get(m.Account, j.account_id)
        old = j.state
        if old in STEPS[:9] and now() >= utc(j.slot):
            transition(j, "SKIPPED")
            write(s, m.Run, a.id, {"from": old, "to": "SKIPPED", "reason": "Not ready at deadline"}, job=j)
            s.commit()
            return
        if (a.paused or a.status != "confirmed") and old not in {"VERIFYING", "ANALYTICS"}:
            return
        if old in STEPS[:8] and queue_only(s, a.id):
            j.next_run = min(utc(j.slot), now() + timedelta(minutes=5))
            s.commit()
            return
        if j.checkpoint.get("running_stage") == old:
            # Lock is ours, so a prior holder disappeared before committing a result.
            j.attempts += 1
            write(
                s,
                m.Run,
                a.id,
                {"stage": old, "event": "interrupted stage recovered", "attempt": j.attempts},
                job=j,
            )
            if j.attempts >= 3 and not j.publish_intent:
                put(j, failed_stage=old, running_stage=None)
                j.state = "DEAD"
                j.error = "Repeated worker interruption"
                s.commit()
                return
        put(j, running_stage=old)
        s.commit()
        try:
            with (
                TemporaryDirectory() as folder,
                trace.get_tracer("cutroom").start_as_current_span("stage." + old) as span,
            ):
                span.set_attribute("job.id", j.id)
                ai = metered(j)
                with ai.reviewing() if isinstance(ai, AI) else nullcontext():
                    graph_step(s, a, j, Path(folder), ai)
            put(j, running_stage=None)
            if old != j.state:
                write(s, m.Run, a.id, {"from": old, "to": j.state, "revision": j.revision}, job=j)
                write(
                    s, m.Message, a.id, {"sender": old, "recipient": j.state, "checkpoint": j.revision}, job=j
                )
            s.commit()
        except Exception as exc:
            s.rollback()
            j = s.get(m.Job, job_id)
            put(j, running_stage=None)
            err = (
                str(exc)[:400]
                if isinstance(exc, (MetaError, ProviderFailure, ValueError, PermissionError))
                else type(exc).__name__
            )
            # Validation messages can contain provider input: keep only the first line.
            j.error = err.splitlines()[0]
            j.attempts += 1
            if isinstance(exc, PermissionError) or isinstance(exc, MetaError) and exc.code in {10, 190, 200}:
                a.status = "reauthorize"
                a.paused = True
            if j.publish_intent and not j.media_id:
                j.state = "UNCERTAIN"
            elif j.attempts >= 3:
                put(j, failed_stage=old)
                j.state = "DEAD"
            j.next_run = now() + timedelta(seconds=30 * 2 ** min(j.attempts, 5))
            write(s, m.Run, a.id, {"stage": old, "error": j.error, "attempt": j.attempts}, job=j)
            s.commit()
