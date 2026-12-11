from datetime import timedelta
from types import SimpleNamespace
from uuid import uuid4
import pytest
from backend.app.evidence import write
from sqlalchemy import select
from backend.app import models as m
from backend.app.db import session, now
from backend.app.harness.policy import authorized, successes
from backend.app.harness.publishing import publish, verify
from backend.app.harness.workflow import advance
from backend.app.agents.qa import fingerprint
from backend.app.security import seal, token_for

pytestmark = pytest.mark.integration


def workspace(s):
    uid = s.scalar(select(m.User.id))
    a = m.Account(
        owner_id=uid,
        remote_id=uuid4().hex,
        username="isolated-test",
        niche="paper",
        paused=False,
        status="confirmed",
    )
    s.add(a)
    s.flush()
    s.add(
        m.Token(
            account_id=a.id,
            encrypted=seal("mock-token"),
            expires_at=now() + timedelta(days=45),
            permissions=[],
        )
    )
    return a


def item(s, a, approved=False, **extra):
    key = str(uuid4())
    render = {"sha256": key, "object": "fixture"}
    cap = {"caption": "Test caption " + key, "hashtags": ["#Test"]}
    digest = fingerprint(render, cap)
    checks = [{"stage": i, "status": "PASS", "evidence": "Simulated gate fixture"} for i in range(1, 11)]
    job = m.Job(
        account_id=a.id,
        state="PUBLISHING",
        slot=now(),
        checkpoint={
            "render": render,
            "metadata": cap,
            "qa_digest": digest,
            "checks": checks,
            "approved_digest": digest if approved else None,
        },
        **extra,
    )
    s.add(job)
    s.flush()
    return job


def test_five_verified_per_account_and_emergency_stop(infra):
    with session() as s:
        a, b = workspace(s), workspace(s)
        future = item(s, a)
        for n in range(5):
            j = item(s, a, True, media_id=str(uuid4()), publish_intent=True)
            j.state = "VERIFYING"
            assert successes(s, a.id) == n
            assert not authorized(s, a, future)
            bad = SimpleNamespace(
                verify=lambda mid, t: {"id": mid, "owner": {"id": b.remote_id}, "media_product_type": "REELS"}
            )
            with pytest.raises(ValueError):
                verify(s, a, j, bad)
            assert successes(s, a.id) == n
            good = SimpleNamespace(
                verify=lambda mid, t: {
                    "id": mid,
                    "owner": {"id": a.remote_id},
                    "media_product_type": "REELS",
                    "permalink": "https://example.org/fixture",
                    "timestamp": now().isoformat(),
                }
            )
            verify(s, a, j, good)
        assert successes(s, a.id) == 5 and authorized(s, a, future)
        assert not authorized(s, b, item(s, b))
        a.paused = True
        assert not authorized(s, a, future)
        a.paused = False
        a.auto_allowed = False
        assert not authorized(s, a, future)
        a.auto_allowed = True
        future.checkpoint = {**future.checkpoint, "metadata": {"caption": "Edited after QA", "hashtags": []}}
        assert not authorized(s, a, future)
        s.rollback()


def test_lost_response_never_reposted_even_after_restart(infra):
    calls = []

    def lose(*args):
        calls.append(1)
        raise TimeoutError("simulated lost publish response")

    fake = SimpleNamespace(status=lambda cid, t: "FINISHED", publish=lose)
    with session() as s:
        a = workspace(s)
        j = item(s, a, True, container_id=str(uuid4()))
        s.commit()
        publish(s, a, j, fake)
        s.commit()
        jid = j.id
    with session() as s:
        j = s.get(m.Job, jid)
        a = s.get(m.Account, j.account_id)
        assert j.publish_intent and j.state == "UNCERTAIN"
        assert successes(s, a.id) == 0
        # Simulate loss of the final transaction after the irreversible intent commit.
        j.state = "PUBLISHING"
        s.commit()
        publish(s, a, j, fake)
        assert calls == [1] and j.state == "UNCERTAIN"
        a.paused = True
        s.commit()


def test_expired_slot_and_interrupted_checkpoint(infra):
    with session() as s:
        a = workspace(s)
        j = m.Job(account_id=a.id, slot=now() - timedelta(seconds=1), state="EDITING")
        hung = m.Job(
            account_id=a.id,
            slot=now() + timedelta(hours=2),
            state="RESEARCH",
            attempts=2,
            checkpoint={"running_stage": "RESEARCH"},
        )
        s.add_all([j, hung])
        s.commit()
        advance(j.id)
        advance(hung.id)
        s.refresh(j)
        s.refresh(hung)
        assert j.state == "SKIPPED" and hung.state == "DEAD" and hung.checkpoint["failed_stage"] == "RESEARCH"
        a.paused = True
        s.commit()


def test_refresh_and_expiration(infra):
    with session() as s:
        a = workspace(s)
        row = s.scalar(select(m.Token).where(m.Token.account_id == a.id))
        row.expires_at = now() + timedelta(days=1)
        fake = SimpleNamespace(refresh=lambda t: {"access_token": "fresh-fixture", "expires_in": 5_100_000})
        assert token_for(s, a, fake) == "fresh-fixture" and row.encrypted != "fresh-fixture"
        row.expires_at = now() - timedelta(seconds=1)
        with pytest.raises(PermissionError):
            token_for(s, a, fake)
        s.rollback()


def test_only_comparable_observations_enter_persisted_learning(infra):
    from backend.app.agents.analyst import baseline, learn

    with session() as s:
        a = workspace(s)
        plan = write(s, m.Experiment, a.id, {"variable": "hook", "metric": "saved", "active": True})
        for i in range(24):
            arm = "A" if i % 2 == 0 else "B"
            context = {"id": plan.id, "arm": arm}
            write(
                s,
                m.Insight,
                a.id,
                {
                    "window": 24,
                    "comparable": True,
                    "experiment": context,
                    "metrics": {"reach": 100, "saved": 1 if arm == "A" else 4},
                },
            )
        write(
            s,
            m.Insight,
            a.id,
            {"window": 24, "comparable": False, "experiment": context, "metrics": {"reach": 1, "saved": 100}},
        )
        learn(s, a.id, context, 24)
        result = s.scalar(select(m.Learning).where(m.Learning.account_id == a.id)).payload
        assert result["sample_sizes"] == [12, 12] and result["recommendation"] == "Retest variant"
        assert baseline(s, a.id, 24, {"reach": 100, "saved": 3})["saved"]["sample_size"] == 24
        s.commit()
        s.expire_all()
        assert s.scalar(select(m.Learning.id).where(m.Learning.account_id == a.id))
        a.paused = True
        s.commit()


def test_provider_budget_receipts_are_durable(infra, monkeypatch, respx_mock):
    from backend.app.harness.workflow import metered
    from backend.app.config import settings
    from backend.app.integrations.ai import ProviderFailure

    cfg = settings()
    monkeypatch.setattr(cfg, "max_provider_calls", 1)
    monkeypatch.setattr(cfg, "openai_api_key", "test")
    respx_mock.post("https://api.openai.com/v1/embeddings").respond(503)
    with session() as s:
        a = workspace(s)
        j = item(s, a)
        j.state = "STRATEGY"
        a.paused = True
        s.commit()
        ai = metered(j)
        with pytest.raises(ProviderFailure):
            ai.embedding("test")
        receipt = s.scalar(select(m.Execution).where(m.Execution.job_id == j.id)).payload
        assert receipt["status"] == "failed" and receipt["error_type"] == "ProviderFailure"
        with pytest.raises(ValueError, match="budget"):
            ai.embedding("again")
