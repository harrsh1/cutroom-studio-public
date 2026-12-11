import base64
import hmac
import json
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, Request, Response, UploadFile
from fastapi.responses import FileResponse, RedirectResponse
from pydantic import BaseModel, Field
from sqlalchemy import delete, func, select
from . import models as m
from .config import settings
from .db import db, now
from .evidence import audit, write
from .harness.locking import exclusive
from .harness.policy import TERMINAL, authorized, successes, valid
from .integrations.meta import Meta
from .integrations.meta_time import meta_time
from .integrations.local_media import installed
from .integrations.public_url import public_https
from .integrations.storage import signed, store
from .security import key, login, opaque, owned, rate_limit, redis, seal, user, token_for
from .schemas import ExperimentPlan
from .scheduler import queue_only, set_queue_only
from video_engine.media import check_upload

api = APIRouter(prefix="/api")


class Credentials(BaseModel):
    username: str = Field(min_length=1, max_length=128)
    password: str = Field(min_length=1, max_length=512)


@api.post("/login")
def signin(body: Credentials, request: Request, response: Response, s=Depends(db)):
    rate_limit("login:" + request.client.host, 12, 300)
    sid = login(s, body.username, body.password)
    response.set_cookie(
        "studio",
        sid,
        httponly=True,
        secure=settings().environment == "production" or settings().origin.startswith("https://"),
        samesite="lax",
        max_age=28800,
        path="/",
    )
    return {"ok": True}


@api.post("/logout")
def logout(request: Request, response: Response, u=Depends(user)):
    redis().delete(key("session", request.cookies["studio"]))
    response.delete_cookie("studio", path="/")
    return {"ok": True}


@api.get("/me")
def me(u=Depends(user), s=Depends(db)):
    c = settings()
    accounts = s.scalars(select(m.Account).where(m.Account.owner_id == u.id).order_by(m.Account.created_at))
    return {
        "username": u.username,
        "accounts": [
            {
                "id": a.id,
                "username": a.username,
                "status": a.status,
                "paused": a.paused,
                "auto_allowed": a.auto_allowed,
                "niche": a.niche,
                "queue_only": queue_only(s, a.id),
            }
            for a in accounts
        ],
        "timezone": c.timezone,
        "interval": c.interval_hours,
        "buffer": c.buffer_slots,
        "environment": c.environment,
        "voice_preview": c.media_backend == "local" and c.voice_sample.is_file(),
        "integrations": {
            "Instagram OAuth": bool(c.meta_app_id and c.meta_config_id and c.meta_app_secret)
            if c.meta_login_mode == "unified"
            else bool(c.instagram_app_id and c.instagram_app_secret),
            "Meta login mode": c.meta_login_mode,
            "OAuth callback": c.redirect_uri,
            "Media URL for Meta": (
                "HTTPS configured; confirm public reachability"
                if public_https(c.s3_public_endpoint or c.s3_endpoint or "https://s3.amazonaws.com")
                else "Local only — configure S3_PUBLIC_ENDPOINT"
            ),
            "OpenAI": bool(c.openai_api_key),
            "Audiovisual review": "Local Gemma 4 E2B" if c.media_backend == "local" else "Google Gemini",
            "Asset rights": "Model-specific licence records"
            if c.media_backend == "local"
            else bool(c.asset_rights_record),
            "Object bucket": c.s3_bucket,
            "Visual generation": "Local Wan 2.1 (images + clips)"
            if c.media_backend == "local"
            else "Runway / OpenAI",
            "Visual mode": c.visual_mode,
            "Speech provider": "Local Kokoro / " + c.local_voice
            if c.media_backend == "local"
            else "Amazon Polly / " + c.polly_region,
            "Transcription": "Local Whisper base.en" if c.media_backend == "local" else "OpenAI Whisper API",
            "Research feed": c.research_feed,
            "Renderer": c.render_engine,
            "Graph API": c.graph_version,
            **(installed(c) if c.media_backend == "local" else {}),
        },
    }


@api.get("/voice-preview")
def voice_preview(u=Depends(user)):
    c = settings()
    if c.media_backend != "local" or not c.voice_sample.is_file():
        raise HTTPException(404, "Voice preview not installed")
    return FileResponse(c.voice_sample, media_type="audio/wav")


@api.post("/oauth/start")
def oauth_start(request: Request, u=Depends(user)):
    rate_limit("oauth:" + u.id, 12, 300)
    state = opaque()
    try:
        url = Meta().authorize(state)
    except ValueError as e:
        raise HTTPException(503, str(e))
    redis().setex(key("oauth", state), 600, json.dumps([u.id, key("bind", request.cookies["studio"])]))
    if settings().meta_login_mode == "unified" and redis().exists(_pending_key(request, u)):
        return {"url": settings().redirect_uri + "?state=" + state + "&resume=1"}
    return {"url": url}


def _pending_key(request, u):
    c = settings()
    return key(
        "pending-unified", "|".join((u.id, request.cookies["studio"], c.meta_app_id, c.meta_config_id))
    )


@api.get("/oauth/callback")
def callback(
    request: Request,
    state: str = "",
    code: str = "",
    error: str = "",
    resume: bool = False,
    u=Depends(user),
    s=Depends(db),
):
    binding = redis().getdel(key("oauth", state))
    if not binding or not hmac.compare_digest(
        binding, json.dumps([u.id, key("bind", request.cookies["studio"])])
    ):
        raise HTTPException(400, "Expired or invalid OAuth state")
    if error or (not code and not resume):
        return RedirectResponse("/?oauth=cancelled#accounts", 303)
    try:
        if settings().meta_login_mode == "unified":
            from cryptography.fernet import Fernet

            pending = _pending_key(request, u)
            cached = None
            if resume:
                ciphertext = redis().getdel(pending)
                if not ciphertext:
                    raise HTTPException(400, "Pending grant expired. Start a fresh connection.")
                cached = Fernet(settings().token_key).decrypt(ciphertext.encode()).decode()
            identity, token, perms = Meta().exchange_unified(
                code, token=cached, remember=lambda v: redis().setex(pending, 600, seal(v))
            )
        else:
            identity, token, perms = Meta().exchange(code)
    except ValueError as exc:
        if settings().meta_login_mode == "unified":
            # Only show controlled validation messages, never HTTP bodies/URLs.
            msg = str(exc)
            if msg.startswith(
                (
                    "code exchange:",
                    "token validation:",
                    "business discovery:",
                    "account discovery:",
                    "Account discovery did not",
                    "Missing grant:",
                    "Select exactly one",
                    "Meta did not validate",
                    "Meta grant expired",
                )
            ):
                raise HTTPException(400, msg) from None
        raise HTTPException(400, "OAuth validation failed; reconnect") from None
    except KeyError as exc:
        allowed = {"access_token", "data", "id", "user_id", "username", "client_business_id", "scopes"}
        field = exc.args[0] if exc.args and exc.args[0] in allowed else "required field"
        raise HTTPException(400, f"Meta response missing {field}; no account connected") from None
    except RuntimeError:
        raise HTTPException(400, "OAuth exchange failed; verify permissions and reconnect") from None
    a = s.scalar(select(m.Account).where(m.Account.remote_id == str(identity["user_id"])).with_for_update())
    if a and a.owner_id != u.id:
        raise HTTPException(409, "Account already belongs to another workspace")
    if not a:
        a = m.Account(owner_id=u.id, remote_id=str(identity["user_id"]), niche=settings().niche)
        s.add(a)
    a.username = identity["username"]
    a.status = "unconfirmed"
    a.paused = True
    s.flush()
    s.execute(delete(m.Token).where(m.Token.account_id == a.id))
    s.add(
        m.Token(
            account_id=a.id,
            encrypted=seal(token["access_token"]),
            expires_at=now() + timedelta(seconds=token["expires_in"]),
            permissions=perms,
        )
    )
    s.execute(delete(m.Setting).where(m.Setting.account_id == a.id, m.Setting.key == "oauth-subject"))
    write(
        s,
        m.Setting,
        a.id,
        {
            "id": str(identity.get("id", identity["user_id"])),
            **{k: identity[k] for k in ("client_business_id", "config_id", "app_id") if k in identity},
        },
        key="oauth-subject",
    )
    audit(s, a, u.id, "oauth.connected")
    s.commit()
    if settings().meta_login_mode == "unified":
        redis().delete(_pending_key(request, u))
    return RedirectResponse(f"/?account={a.id}#accounts", 303)


@api.post("/oauth/deauthorize")
async def deauthorize(request: Request, s=Depends(db)):
    secret = (
        settings().meta_app_secret
        if settings().meta_login_mode == "unified"
        else settings().instagram_app_secret
    )
    if not secret:
        raise HTTPException(503, "OAuth not configured")
    form = await request.form()
    try:
        mac, data = str(form["signed_request"]).split(".", 1)
        decode = lambda v: base64.urlsafe_b64decode(v + "=" * (-len(v) % 4))
        if not hmac.compare_digest(decode(mac), hmac.digest(secret.encode(), data.encode(), "sha256")):
            raise ValueError
        payload = json.loads(decode(data))
        if payload["algorithm"].upper() != "HMAC-SHA256":
            raise ValueError
        uid = str(payload["user_id"])
    except (KeyError, ValueError, TypeError):
        raise HTTPException(400, "Invalid signed callback") from None
    a = s.scalar(select(m.Account).where(m.Account.remote_id == uid).with_for_update())
    if not a:
        ident = s.scalar(
            select(m.Setting).where(
                m.Setting.key == "oauth-subject", m.Setting.payload["id"].as_string() == uid
            )
        )
        a = s.get(m.Account, ident.account_id, with_for_update=True) if ident else None
    if a:
        a.status = "reauthorize"
        a.paused = True
        s.execute(delete(m.Token).where(m.Token.account_id == a.id))
        audit(s, a, "Meta", "oauth.revoked")
        s.commit()
    return {"ok": True}


class Change(BaseModel):
    action: str
    value: str = Field(default="", max_length=256)


@api.post("/accounts/{aid}/control")
def control(aid: UUID, body: Change, u=Depends(user), s=Depends(db)):
    a = owned(s, u.id, str(aid), True)
    if body.action == "confirm" and a.status == "unconfirmed":
        a.status = "confirmed"
    elif body.action == "disconnect":
        s.execute(delete(m.Token).where(m.Token.account_id == a.id))
        a.status = "disconnected"
        a.paused = True
    elif body.action in {"pause", "stop"}:
        a.paused = True
        if body.action == "stop":
            a.auto_allowed = False
    elif body.action == "resume" and a.status == "confirmed":
        a.paused = False
    elif body.action in {"queue-only", "generate-and-publish"}:
        set_queue_only(s, a, body.action == "queue-only")
    elif body.action in {"auto-on", "auto-off"}:
        a.auto_allowed = body.action == "auto-on"
        if not a.auto_allowed:
            for job in s.scalars(
                select(m.Job).where(
                    m.Job.account_id == a.id,
                    m.Job.state == "PUBLISHING",
                    m.Job.publish_intent == False,
                    m.Job.container_id.is_(None),
                )
            ):
                if not job.checkpoint.get("approved_digest"):
                    job.state = "APPROVAL"
                    job.next_run = now()
    elif body.action == "niche" and body.value.strip():
        a.niche = body.value.strip()
        write(s, m.Brand, a.id, {"niche": a.niche})
    else:
        raise HTTPException(409, "Action not available for this account")
    audit(s, a, u.id, body.action)
    s.commit()
    return {"ok": True}


def job_summary(j):
    p = j.checkpoint
    return {
        "id": j.id,
        "title": p.get("brief", {}).get("topic", "Scheduled production"),
        "state": j.state,
        "slot": j.slot,
        "revision": j.revision,
        "error": j.error,
        "updated_at": j.updated_at,
        "has_video": "render" in p,
        "can_reschedule": j.state in {"APPROVAL", "PUBLISHING"}
        and not (j.publish_intent or j.container_id or j.media_id),
        "attempts": j.attempts,
    }


@api.get("/accounts/{aid}/overview")
def overview(aid: UUID, u=Depends(user), s=Depends(db)):
    a = owned(s, u.id, str(aid))

    def count(cls, *filters):
        return s.scalar(select(func.count()).select_from(cls).where(cls.account_id == a.id, *filters))

    runs = count(m.QA)
    approved = successes(s, a.id)
    return {
        "queued": count(m.Job, m.Job.state.not_in(TERMINAL)),
        "generated": count(m.Render),
        "published": count(m.Reel),
        "qa_rate": round(100 * count(m.QA, m.QA.payload["passed"].as_boolean() == True) / runs)
        if runs
        else None,
        "failed": count(m.Job, m.Job.state.in_(["DEAD", "UNCERTAIN"])),
        "approved": approved,
        "autonomous": approved >= 5 and a.auto_allowed,
        "next_slot": s.scalar(
            select(func.min(m.Job.slot)).where(
                m.Job.account_id == a.id, m.Job.slot > now(), m.Job.state.not_in(TERMINAL)
            )
        ),
        "recent_performance": (
            s.scalars(
                select(m.Insight.payload)
                .where(m.Insight.account_id == a.id)
                .order_by(m.Insight.created_at.desc())
                .limit(1)
            ).first()
        ),
    }


@api.get("/accounts/{aid}/jobs")
def jobs(aid: UUID, u=Depends(user), s=Depends(db)):
    a = owned(s, u.id, str(aid))
    return [
        job_summary(j)
        for j in s.scalars(
            select(m.Job).where(m.Job.account_id == a.id).order_by(m.Job.slot.desc()).limit(150)
        )
    ]


def find_job(s, aid, jid):
    j = s.scalar(select(m.Job).where(m.Job.account_id == aid, m.Job.id == jid))
    if not j:
        raise HTTPException(404, "Job not found")
    return j


@api.get("/accounts/{aid}/jobs/{jid}")
def detail(aid: UUID, jid: UUID, u=Depends(user), s=Depends(db)):
    a = owned(s, u.id, str(aid))
    j = find_job(s, a.id, str(jid))
    p = j.checkpoint
    return {
        **job_summary(j),
        "can_reschedule": j.state in {"APPROVAL", "PUBLISHING"}
        and not (j.publish_intent or j.container_id or j.media_id),
        **{
            k: p.get(k)
            for k in ("brief", "timeline", "metadata", "checks", "transcript", "qa_digest", "approved_digest")
        },
        "preview": signed(p["render"]["object"], version=p["render"].get("version_id"))
        if "render" in p
        else None,
    }


class Decision(BaseModel):
    action: str
    digest: str = ""
    reason: str = Field(default="", max_length=400)
    media_id: str = Field(default="", max_length=80)
    local_time: str = Field(default="", max_length=16)
    expected_slot: datetime | None = None


@api.post("/accounts/{aid}/jobs/{jid}")
def decision(aid: UUID, jid: UUID, body: Decision, u=Depends(user), s=Depends(db)):
    with exclusive("job:" + str(jid)) as locked:
        if not locked:
            raise HTTPException(409, "Job is running")
        a = owned(s, u.id, str(aid), True)
        j = find_job(s, a.id, str(jid))
        if (
            body.action in {"reschedule", "approve"}
            and body.expected_slot is not None
            and body.expected_slot != j.slot
        ):
            raise HTTPException(
                409, "Schedule changed in another session. Reopen this Reel to see the saved time."
            )
        if body.action == "reschedule" or (body.action == "approve" and body.local_time):
            if j.state not in {"APPROVAL", "PUBLISHING"} or j.publish_intent or j.container_id or j.media_id:
                raise HTTPException(409, "Only queued Reels whose upload has not started can be moved")
            try:
                local = datetime.strptime(body.local_time, "%Y-%m-%dT%H:%M")
            except ValueError:
                raise HTTPException(422, "Choose a date and time to the nearest minute") from None
            zone = ZoneInfo(settings().timezone)
            new = local.replace(tzinfo=zone).astimezone(timezone.utc)
            if (
                new.astimezone(zone).replace(tzinfo=None) != local
                or local.replace(tzinfo=zone, fold=1).utcoffset() != local.replace(tzinfo=zone).utcoffset()
            ):
                raise HTTPException(422, "Choose an unambiguous local time outside the clock change")
            if new <= now():
                raise HTTPException(422, "Choose a future time")
            if s.scalar(
                select(m.Job.id).where(m.Job.account_id == a.id, m.Job.id != j.id, m.Job.slot == new)
            ):
                raise HTTPException(409, "Another Reel already has that slot")
            old = j.slot
            j.slot = new
            j.next_run = new if j.state == "PUBLISHING" else now()
            j.checkpoint = {k: v for k, v in j.checkpoint.items() if k != "manual_due"}
            audit(
                s,
                a,
                u.id,
                "schedule.changed",
                job_id=j.id,
                previous_slot=old.isoformat(),
                new_slot=new.isoformat(),
            )
        if (
            body.action in {"approve", "reject"}
            and j.state == "APPROVAL"
            and now() < j.slot
            and valid(j)
            and body.digest == j.checkpoint["qa_digest"]
        ):
            j.checkpoint = {
                **j.checkpoint,
                "approved_digest": body.digest if body.action == "approve" else None,
            }
            j.state = "PUBLISHING" if body.action == "approve" else "REJECTED"
            j.next_run = j.slot
            write(
                s,
                m.Approval,
                a.id,
                {"status": body.action, "digest": body.digest, "actor": u.id, "reason": body.reason},
                job=j,
            )
        elif (
            body.action == "reconcile"
            and j.state == "UNCERTAIN"
            and j.publish_intent
            and j.container_id
            and body.media_id.isdecimal()
        ):
            meta = Meta()
            try:
                token = token_for(s, a, meta)
                if meta.status(j.container_id, token) != "PUBLISHED":
                    raise ValueError
                data = meta.request(
                    "GET",
                    meta.base + "/" + body.media_id,
                    token,
                    params={"fields": "id,owner,media_product_type,caption,timestamp"},
                )
                intent = s.scalar(
                    select(m.Execution).where(
                        m.Execution.account_id == a.id, m.Execution.key == "publish:" + j.id
                    )
                )
                cap = j.checkpoint["metadata"]
                if (
                    not intent
                    or str(data["id"]) != body.media_id
                    or str(data["owner"]["id"]) != a.remote_id
                    or data["media_product_type"] != "REELS"
                    or data["caption"] != cap["caption"] + "\n\n" + " ".join(cap["hashtags"])
                    or abs((meta_time(data["timestamp"]) - intent.created_at).total_seconds()) > 600
                ):
                    raise ValueError
            except (RuntimeError, ValueError, KeyError, PermissionError):
                raise HTTPException(409, "Instagram evidence did not match this publish attempt") from None
            j.media_id, j.state, j.next_run, j.error = body.media_id, "VERIFYING", now(), None
        elif (
            body.action == "retry"
            and j.state == "DEAD"
            and j.media_id
            and j.checkpoint.get("failed_stage") in {"VERIFYING", "ANALYTICS"}
        ):
            j.state, j.attempts, j.error, j.next_run = j.checkpoint["failed_stage"], 0, None, now()
        elif body.action == "retry" and j.state == "DEAD" and not j.publish_intent and now() < j.slot:
            failed = j.checkpoint.get("failed_stage")
            if not failed:
                failed = "STRATEGY"
                j.revision += 1
            j.state, j.attempts, j.error, j.next_run = failed, 0, None, now()
        elif (
            body.action == "publish-now"
            and j.state in {"APPROVAL", "PUBLISHING"}
            and not j.publish_intent
            and not j.container_id
            and authorized(s, a, j)
            and now() < j.slot
        ):
            j.checkpoint = {**j.checkpoint, "manual_due": now().isoformat()}
            j.state = "PUBLISHING"
            j.next_run = now()
        elif body.action != "reschedule":
            raise HTTPException(409, "State, approval digest or publishing gate rejected this action")
        audit(s, a, u.id, body.action, job_id=j.id)
        s.commit()
    return {"ok": True, "slot": j.slot, "state": j.state}


TABLES = {
    "references": m.Reference,
    "style": m.Style,
    "trends": m.Trend,
    "qa": m.Check,
    "published": m.Reel,
    "analytics": m.Insight,
    "experiments": m.Experiment,
    "learning": m.Learning,
    "activity": m.Run,
    "audit": m.Audit,
}


@api.get("/accounts/{aid}/library/{kind}")
def library(aid: UUID, kind: str, u=Depends(user), s=Depends(db)):
    a = owned(s, u.id, str(aid))
    cls = TABLES.get(kind)
    if not cls:
        raise HTTPException(404, "Unknown library")
    return [
        {
            "id": r.id,
            "job_id": r.job_id,
            "created_at": r.created_at,
            "payload": r.payload,
            **({"version": r.version} if kind == "style" else {}),
        }
        for r in s.scalars(
            select(cls).where(cls.account_id == a.id).order_by(cls.created_at.desc()).limit(120)
        )
    ]


@api.post("/accounts/{aid}/references")
def upload(aid: UUID, file: UploadFile, u=Depends(user), s=Depends(db)):
    a = owned(s, u.id, str(aid))
    rate_limit("upload:" + u.id, 12, 3600)
    if file.content_type not in {"video/mp4", "video/quicktime"}:
        raise HTTPException(415, "Upload an MP4 or QuickTime video")
    with TemporaryDirectory() as tmp:
        path = Path(tmp) / "source.mp4"
        total = 0
        with path.open("wb") as dest:
            while chunk := file.file.read(1024 * 1024):
                total += len(chunk)
                if total > settings().upload_mb * 1024**2:
                    raise HTTPException(413, "Reference exceeds upload limit")
                dest.write(chunk)
        try:
            check_upload(path)
        except (ValueError, RuntimeError, KeyError):
            raise HTTPException(422, "Invalid or unsupported reference video") from None
        data = store(a.id, path, "video/mp4")
    existing = s.scalar(
        select(m.Reference).where(m.Reference.account_id == a.id, m.Reference.key == data["sha256"])
    )
    if existing:
        if existing.payload["status"] == "failed":
            existing.payload = {**existing.payload, "status": "queued"}
            s.commit()
        return {"id": existing.id}
    ref = write(
        s,
        m.Reference,
        a.id,
        {**data, "name": Path(file.filename or "Reference").name[:160], "status": "queued"},
        key=data["sha256"],
    )
    audit(s, a, u.id, "reference.uploaded", reference_id=ref.id)
    s.commit()
    return {"id": ref.id}


@api.post("/accounts/{aid}/experiments")
def experiment(aid: UUID, body: ExperimentPlan, u=Depends(user), s=Depends(db)):
    a = owned(s, u.id, str(aid), True)
    if body.control.casefold() == body.variant.casefold():
        raise HTTPException(422, "Treatments must differ")
    for exp in s.scalars(
        select(m.Experiment).where(
            m.Experiment.account_id == a.id, m.Experiment.payload["active"].as_boolean() == True
        )
    ):
        exp.payload = {**exp.payload, "active": False}
    row = write(s, m.Experiment, a.id, {**body.model_dump(), "active": True})
    audit(s, a, u.id, "experiment.started", experiment_id=row.id)
    s.commit()
    return {"id": row.id}
