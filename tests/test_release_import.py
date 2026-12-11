"""Account-owned staging with the real PostgreSQL/Redis/S3 test infrastructure."""

from datetime import timedelta
import hashlib
import json
from uuid import uuid4
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, func
from backend.app import models as m
from backend.app.config import settings
from backend.app.db import session, now
from backend.app.harness.policy import authorized, successes, valid
from backend.app.integrations.public_url import public_https
from backend.app.release_catalog import Release
from backend.app import release_queue
from backend.app.scheduler import slots, buffer, queue_only


@pytest.mark.parametrize(
    "url,expected",
    [
        ("http://cdn.example.org/object", False),
        ("https://127.0.0.1/x", False),
        ("https://[::1]/x", False),
        ("https://blob.localhost/x", False),
        ("https://user:password@cdn.example.org/x", False),
        ("https://cdn.example.org/x?X-Amz-Signature=fixture", True),
    ],
)
def test_media_url_scope(url, expected):
    assert public_https(url) is expected


def fixture_catalog(root):
    # Synthetic QA receipts are generated only in this disposable test.
    def sha(data):
        return hashlib.sha256(data).hexdigest()

    catalog = {}
    for slug in ("one", "two"):
        folder = root / slug
        (folder / "evidence").mkdir(parents=True)
        body = ("synthetic staging fixture " + slug).encode()
        cap = f"Caption for {slug}.\n\n#Test\n"
        report = json.dumps(
            {
                "sha256": sha(body),
                "passed": 10,
                "checks": [
                    {
                        "stage": i,
                        "name": f"stage {i}",
                        "status": "PASS",
                        "evidence": {"fixture": True},
                        "timestamp_s": 0,
                        "severity": "info",
                        "correction": "",
                        "checked_at": now().isoformat(),
                    }
                    for i in range(1, 11)
                ],
            }
        )
        (folder / (slug + ".mp4")).write_bytes(body)
        (folder / "caption.txt").write_text(cap, encoding="utf8")
        (folder / "evidence/qa.json").write_text(report, encoding="utf8")
        catalog[slug] = Release(
            slug, slug, slug, "fixture", sha(body), sha(cap.encode()), sha(report.encode())
        )
    return catalog


@pytest.mark.integration
def test_import_plan_approval_idempotency_and_account_isolation(infra, monkeypatch, tmp_path):
    from backend.app.main import app

    c = settings()
    monkeypatch.setattr(c, "export_root", tmp_path)
    monkeypatch.setattr(release_queue, "CATALOG", fixture_catalog(tmp_path))
    with session() as s:
        u = s.scalar(select(m.User).where(m.User.username == c.admin_username))
        other = m.User(username="release-test-" + uuid4().hex, password_hash="test-only")
        s.add(other)
        s.flush()
        a = m.Account(
            owner_id=u.id,
            remote_id=uuid4().hex,
            username="release-fixture",
            status="confirmed",
            paused=True,
            niche="test",
        )
        b = m.Account(
            owner_id=other.id, remote_id=uuid4().hex, username="unowned", status="confirmed", niche="test"
        )
        s.add_all([a, b])
        s.commit()
        aid, bid = a.id, b.id
        occupied = slots(now() + timedelta(minutes=10), c.interval_hours, 1, c.timezone)[0]
        s.add(m.Job(account_id=aid, slot=occupied, state="IDLE"))
        s.commit()
    headers = {"Origin": c.origin, "X-Studio-Request": "1"}
    with TestClient(app, base_url=c.origin) as web:
        assert web.get("/api/release-library").status_code == 401
        assert web.post(
            "/api/login", headers=headers, json={"username": c.admin_username, "password": c.admin_password}
        ).is_success
        assert all(item["ready"] for item in web.get("/api/release-library").json())
        selection = {"ids": ["one", "two"], "queue_only": True}
        base = f"/api/accounts/{aid}/releases"
        assert (
            web.post(f"/api/accounts/{bid}/releases/plan", headers=headers, json=selection).status_code == 404
        )
        assert web.post(base + "/plan", headers=headers, json={"ids": ["../../.env"]}).status_code == 422
        plan = web.post(base + "/plan", headers=headers, json=selection).json()
        from datetime import datetime

        assert datetime.fromisoformat(plan["items"][0]["slot"]) == occupied + timedelta(
            hours=c.interval_hours
        )
        assert datetime.fromisoformat(plan["items"][1]["slot"]) == occupied + timedelta(
            hours=2 * c.interval_hours
        )
        ready = {**selection, "plan_id": plan["plan_id"]}
        assert (
            web.post(base + "/stage", headers=headers, json={**ready, "plan_id": "0" * 64}).status_code == 409
        )
        # Tampering with the last item rolls back the entire database batch.
        cap = tmp_path / "two" / "caption.txt"
        old = cap.read_text(encoding="utf8")
        cap.write_text("Changed\n\n#Test\n", encoding="utf8")
        assert web.post(base + "/stage", headers=headers, json=ready).status_code == 409
        with session() as s:
            assert s.scalar(select(func.count()).select_from(m.Job).where(m.Job.account_id == aid)) == 1
        cap.write_text(old, encoding="utf8")
        resp = web.post(base + "/stage", headers=headers, json=ready)
        assert resp.is_success, resp.text
        assert resp.json()["created"] == 2
        assert web.post(base + "/stage", headers=headers, json=ready).json()["created"] == 0
        jid = resp.json()["items"][0]["job_id"]
        detail = web.get(f"/api/accounts/{aid}/jobs/{jid}").json()
        from zoneinfo import ZoneInfo

        zone = ZoneInfo(c.timezone)
        endpoint = f"/api/accounts/{aid}/jobs/{jid}"
        other = datetime.fromisoformat(resp.json()["items"][1]["slot"]).astimezone(zone)
        move = lambda local: web.post(
            endpoint,
            headers=headers,
            json={"action": "reschedule", "local_time": local.strftime("%Y-%m-%dT%H:%M")},
        )
        assert move(other).status_code == 409
        assert move(now() - timedelta(days=2)).status_code == 422
        chosen = other + timedelta(minutes=37)
        assert move(chosen).is_success
        assert datetime.fromisoformat(web.get(endpoint).json()["slot"]) == chosen
        assert detail["has_video"] and detail["state"] == "APPROVAL" and detail["approved_digest"] is None
        assert len(detail["checks"]) == 10 and detail["preview"]
        with session() as s:
            a = s.get(m.Account, aid)
            j = s.get(m.Job, jid)
            assert queue_only(s, aid) and a.paused and successes(s, aid) == 0 and valid(j)
            a.paused = False
            s.flush()
            assert not authorized(s, a, j)
            count = lambda: s.scalar(select(func.count()).select_from(m.Job).where(m.Job.account_id == aid))
            n = count()
            buffer(s, a)
            assert count() == n
            s.rollback()
        new_slot = chosen + timedelta(minutes=12)
        approval = {
            "action": "approve",
            "digest": detail["qa_digest"],
            "local_time": new_slot.strftime("%Y-%m-%dT%H:%M"),
        }
        assert (
            web.post(
                endpoint, headers=headers, json={**approval, "expected_slot": detail["slot"]}
            ).status_code
            == 409
        )
        assert web.post(endpoint, headers=headers, json={**approval, "digest": "stale-qa"}).status_code == 409
        assert datetime.fromisoformat(web.get(endpoint).json()["slot"]) == chosen
        assert web.post(
            f"/api/accounts/{aid}/jobs/{jid}",
            headers=headers,
            json={**approval, "expected_slot": chosen.isoformat()},
        ).is_success
        with session() as s:
            j = s.get(m.Job, jid)
            assert j.next_run == j.slot == new_slot
            assert (
                j.state == "PUBLISHING"
                and not j.publish_intent
                and j.media_id is None
                and successes(s, aid) == 0
            )


def test_import_rejects_changed_video_or_report(monkeypatch, tmp_path):
    monkeypatch.setattr(settings(), "export_root", tmp_path)
    release = fixture_catalog(tmp_path)["one"]
    p = tmp_path / "one" / "one.mp4"
    old = p.read_bytes()
    p.write_bytes(old + b"x")
    with pytest.raises(release_queue.QueueConflict, match="Master"):
        release_queue.inspect_release(release)
    p.write_bytes(old)
    qa = tmp_path / "one" / "evidence" / "qa.json"
    qa.write_text(qa.read_text().replace("PASS", "FAIL", 1))
    with pytest.raises(release_queue.QueueConflict, match="receipt"):
        release_queue.inspect_release(release)
