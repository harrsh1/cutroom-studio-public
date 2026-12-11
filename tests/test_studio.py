from datetime import timedelta
from pathlib import Path
from uuid import uuid4
import httpx
import pytest
from sqlalchemy import func, select, text
from fastapi.testclient import TestClient
from .fixtures_ai import FixtureAI
from backend.app import models as m
from backend.app.config import settings
from backend.app.db import session, now, engine
from backend.app.harness import workflow
from backend.app.harness.locking import exclusive
from backend.app.harness.policy import authorized, successes
from backend.app.integrations.meta import Meta, SCOPES
from backend.app.integrations.storage import download
from backend.app.scheduler import buffer

pytestmark = pytest.mark.integration


def test_distributed_job_mutex_and_schema(infra):
    with exclusive("test:duplicate") as one, exclusive("test:duplicate") as two:
        assert one and not two
    with engine().connect() as c:
        assert c.scalar(text("select count(*) from pg_tables where schemaname=current_schema()")) == 32
        assert c.scalar(text("select version_num from alembic_version")) == "001"


def test_real_celery_delivery(infra):
    from celery.contrib.testing.worker import start_worker
    from backend.app.worker import celery, tick

    queue = "fixture-" + uuid4().hex
    with start_worker(celery, perform_ping_check=False, pool="solo", queues=[queue], shutdown_timeout=15):
        assert tick.apply_async(queue=queue).get(timeout=15) == {"dispatched": 0}


@pytest.mark.render
def test_oauth_to_verified_observation(infra, monkeypatch, respx_mock, tmp_path):
    from backend.app.main import app
    from backend.app.worker import observe, reference
    from backend.app import worker
    from video_engine.media import probe
    from video_engine.render import render_timeline
    from backend.app.schemas import Timeline

    cfg = settings()
    headers = {"Origin": cfg.origin, "X-Studio-Request": "1"}
    fx = FixtureAI()
    monkeypatch.setattr(workflow, "metered", lambda j: fx)
    monkeypatch.setattr(worker, "AI", lambda: fx)
    base = Meta().base
    token = "simulated-not-a-real-token"
    ident = {"user_id": "10001", "username": "test_fixture", "account_type": "BUSINESS"}
    respx_mock.post("https://api.instagram.com/oauth/access_token").respond(
        json={
            "data": [{"permissions": ",".join(SCOPES), "user_id": "10001", "access_token": "fixture-short"}]
        }
    )
    respx_mock.get("https://graph.instagram.com/access_token").respond(
        json={"access_token": token, "expires_in": 5100000}
    )
    respx_mock.get(base + "/me").respond(json=ident)
    respx_mock.get(cfg.research_feed).respond(
        content=b'<rss version="2.0"><channel><item><title>Fold paper</title><link>https://example.org/paper</link><description>Make a paper circle and fold it.</description></item></channel></rss>'
    )
    respx_mock.get("https://hn.algolia.com/api/v1/search").respond(json={"hits": []})
    respx_mock.get(base + "/10001/content_publishing_limit").respond(
        json={"data": [{"quota_usage": 0, "config": {"quota_total": 100}}]}
    )
    container = respx_mock.post(base + "/10001/media").respond(json={"id": "container-1"})
    respx_mock.get(base + "/container-1").respond(json={"status_code": "FINISHED"})
    publication = respx_mock.post(base + "/10001/media_publish").respond(json={"id": "media-1"})
    respx_mock.get(base + "/media-1").respond(
        json={
            "id": "media-1",
            "owner": {"id": "10001"},
            "media_product_type": "REELS",
            "permalink": "https://example.org/simulated",
            "timestamp": now().strftime("%Y-%m-%dT%H:%M:%S%z"),
        }
    )

    def metric(req):
        k = req.url.params["metric"]
        return httpx.Response(200, json={"data": [] if k != "reach" else [{"values": [{"value": 41}]}]})

    respx_mock.get(base + "/media-1/insights").mock(side_effect=metric)
    with TestClient(app, base_url=cfg.origin) as web:
        assert web.get("/api/me").status_code == 401
        assert web.post("/api/login", json={}).status_code == 403
        assert web.post(
            "/api/login",
            headers=headers,
            json={"username": cfg.admin_username, "password": cfg.admin_password},
        ).is_success
        auth = web.post("/api/oauth/start", headers=headers, json={}).json()
        state = httpx.URL(auth["url"]).params["state"]
        cb = "/api/oauth/callback?code=mock&state=" + state
        assert web.get(cb, follow_redirects=False).status_code == 303
        assert web.get(cb, follow_redirects=False).status_code == 400
        me = web.get("/api/me").json()
        assert token not in str(me)
        aid = next(a["id"] for a in me["accounts"] if a["username"] == "test_fixture")
        root = "/api/accounts/" + aid
        for c in ["confirm", "resume"]:
            assert web.post(root + "/control", headers=headers, json={"action": c}).is_success
        with session() as s:
            assert s.scalar(select(m.Token)).encrypted != token
            a = s.get(m.Account, aid)
            buffer(s, a)
            s.commit()
            buffer(s, a)
            s.commit()
            assert (
                s.scalar(select(func.count()).select_from(m.Job).where(m.Job.account_id == aid))
                == cfg.buffer_slots
            )
            jid = s.scalar(select(m.Job.id).where(m.Job.account_id == aid).order_by(m.Job.slot))
        for _ in range(9):
            with session() as s:
                if s.get(m.Job, jid).state == "APPROVAL":
                    break
            workflow.advance(jid)
        detail = web.get(root + "/jobs/" + jid).json()
        assert detail["state"] == "APPROVAL", (detail, web.get(root + "/library/activity").json())
        assert len(detail["checks"]) == 10 and all(x["status"] == "PASS" for x in detail["checks"])
        assert set(fx.calls) >= {f"qa:{i}" for i in [2, 3, 4, 5, 7, 9, 10]}
        endpoint = root + "/jobs/" + jid
        assert web.post(endpoint, headers=headers, json={"action": "publish-now"}).status_code == 409
        assert (
            web.post(endpoint, headers=headers, json={"action": "approve", "digest": "stale"}).status_code
            == 409
        )
        assert web.post(
            endpoint, headers=headers, json={"action": "approve", "digest": detail["qa_digest"]}
        ).is_success
        assert web.post(endpoint, headers=headers, json={"action": "publish-now"}).is_success
        workflow.advance(jid)
        assert container.call_count == 1 and publication.call_count == 0
        with session() as s:
            j = s.get(m.Job, jid)
            j.next_run = now()
            s.commit()
        for _ in range(5):
            workflow.advance(jid)
        assert publication.call_count == 1
        with session() as s:
            j = s.get(m.Job, jid)
            assert j.state == "COMPLETED" and j.media_id == "media-1" and j.publish_intent
            assert successes(s, aid) == 1
            t = s.scalar(select(m.Scheduled).where(m.Scheduled.job_id == jid).order_by(m.Scheduled.due))
            t.due = now() - timedelta(seconds=1)
            s.commit()
            tid = t.id
            video = download(j.checkpoint["render"], tmp_path / "fixture.mp4")
            timeline = Timeline.model_validate(j.checkpoint["timeline"])
        observe(tid)
        observe(tid)
        readings = web.get(root + "/library/analytics").json()
        assert len(readings) == 1 and readings[0]["payload"]["metrics"] == {"reach": 41}
        assert "views" in readings[0]["payload"]["unavailable"]
        # Exercise a real Remotion/Chromium render independently of the FFmpeg path.
        monkeypatch.setattr(cfg, "render_engine", "remotion")
        work = tmp_path / "remotion"
        work.mkdir()
        second = render_timeline(timeline, work)
        assert probe(second)["streams"][0]["codec_name"] == "h264"
        for i, path in enumerate([video, second], 1):
            with path.open("rb") as f:
                r = web.post(
                    root + "/references", headers=headers, files={"file": ("reference.mp4", f, "video/mp4")}
                )
            assert r.is_success, r.text
            reference(r.json()["id"])
            profiles = web.get(root + "/library/style").json()
            assert profiles[0]["version"] == i and len(profiles[0]["payload"]["reference_ids"]) == i
        # A negative independent review must survive the checkpoint and invalidate
        # any previous approval; correction always produces a new revision.
        original = fx.watch

        def reject_final(role, *args):
            out = original(role, *args)
            if role == "qa:10":
                out.status = "FAIL"
                out.correction = "Replace the abrupt ending"
            return out

        monkeypatch.setattr(fx, "watch", reject_final)
        with session() as s:
            prev = s.get(m.Job, jid)
            bad = m.Job(
                account_id=aid, state="QA", slot=now() + timedelta(days=2), checkpoint=dict(prev.checkpoint)
            )
            s.add(bad)
            s.commit()
            badid = bad.id
        workflow.advance(badid)
        with session() as s:
            bad = s.get(m.Job, badid)
            assert bad.state == "STRATEGY" and bad.revision == 2 and bad.checkpoint["approved_digest"] is None
            assert not authorized(s, s.get(m.Account, aid), bad)
            assert bad.checkpoint["checks"][-1]["status"] == "FAIL"
        if __import__("os").environ.get("CUTROOM_EXPORT_FIXTURE") == "1":
            import json, shutil

            output = Path(".runtime/test-evidence")
            output.mkdir(parents=True, exist_ok=True)
            shutil.copy2(second, output / "simulated-remotion-master.mp4")
            (output / "report.json").write_text(
                json.dumps(
                    {
                        "mode": "TEST FIXTURE: synthetic tones, generated test shapes; AI and Meta mocked",
                        "checks": detail["checks"],
                        "streams": probe(second)["streams"],
                    },
                    indent=2,
                )
            )
        assert web.post(root + "/control", json={"action": "disconnect"}, headers=headers).is_success
        assert (
            next(a for a in web.get("/api/me").json()["accounts"] if a["id"] == aid)["status"]
            == "disconnected"
        )
