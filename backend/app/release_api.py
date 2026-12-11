from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from botocore.exceptions import BotoCoreError, ClientError
from .config import settings
from .db import db
from .security import owned, user, rate_limit
from . import release_queue

releases = APIRouter(prefix="/api")


def studio_owner(u=Depends(user)):
    if u.username != settings().admin_username:
        raise HTTPException(403, "This release library belongs to the studio owner")
    return u


class Selection(BaseModel):
    ids: list[str] = Field(min_length=1, max_length=4)
    queue_only: bool = True


class Staging(Selection):
    plan_id: str = Field(pattern=r"^[0-9a-f]{64}$")


@releases.get("/release-library")
def library(u=Depends(studio_owner)):
    return release_queue.library()


@releases.post("/accounts/{aid}/releases/plan")
def preview(aid: UUID, body: Selection, u=Depends(studio_owner), s=Depends(db)):
    account = owned(s, u.id, str(aid))
    try:
        return release_queue.plan(s, account, body.ids, body.queue_only)
    except release_queue.QueueConflict as exc:
        raise HTTPException(409, str(exc)) from None
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from None


@releases.post("/accounts/{aid}/releases/stage")
def stage(aid: UUID, body: Staging, u=Depends(studio_owner), s=Depends(db)):
    rate_limit("stage:" + u.id, 24, 300)
    account = owned(s, u.id, str(aid), True)
    try:
        return release_queue.stage(s, account, u.id, body.ids, body.plan_id, body.queue_only)
    except release_queue.QueueConflict as exc:
        raise HTTPException(409, str(exc)) from None
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from None
    except (BotoCoreError, ClientError, OSError):
        raise HTTPException(
            503, "Could not stage the verified files; check export storage and the S3 bucket"
        ) from None
