"""Account-owned, versioned evidence. Composite FKs prevent cross-account joins."""

import uuid
from datetime import datetime
from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column
from pgvector.sqlalchemy import Vector
from .db import Base, now

Doc = JSON().with_variant(JSONB, "postgresql")


class Row:
    id: Mapped[str] = mapped_column(Uuid(as_uuid=False), primary_key=True, default=lambda: str(uuid.uuid4()))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now, onupdate=now)


class User(Row, Base):
    __tablename__ = "users"
    username: Mapped[str] = mapped_column(String(128), unique=True)
    password_hash: Mapped[str] = mapped_column(Text)
    role: Mapped[str] = mapped_column(String(32), default="owner")


class Account(Row, Base):
    __tablename__ = "instagram_accounts"
    owner_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    remote_id: Mapped[str] = mapped_column(String(80), unique=True)
    username: Mapped[str] = mapped_column(String(128))
    status: Mapped[str] = mapped_column(String(32), default="unconfirmed")
    paused: Mapped[bool] = mapped_column(Boolean, default=True)
    auto_allowed: Mapped[bool] = mapped_column(Boolean, default=True)
    niche: Mapped[str] = mapped_column(String(256))


class Token(Row, Base):
    __tablename__ = "oauth_tokens"
    account_id: Mapped[str] = mapped_column(ForeignKey("instagram_accounts.id"), unique=True)
    encrypted: Mapped[str] = mapped_column(Text)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    permissions: Mapped[list] = mapped_column(Doc)


class Job(Row, Base):
    __tablename__ = "publishing_jobs"
    __table_args__ = (UniqueConstraint("account_id", "slot"), UniqueConstraint("id", "account_id"))
    account_id: Mapped[str] = mapped_column(ForeignKey("instagram_accounts.id"), index=True)
    slot: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    state: Mapped[str] = mapped_column(String(32), default="IDLE", index=True)
    checkpoint: Mapped[dict] = mapped_column(Doc, default=dict)
    attempts: Mapped[int] = mapped_column(default=0)
    revision: Mapped[int] = mapped_column(default=1)
    next_run: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now, index=True)
    error: Mapped[str | None] = mapped_column(Text)
    container_id: Mapped[str | None] = mapped_column(String(80), unique=True)
    publish_intent: Mapped[bool] = mapped_column(default=False)
    media_id: Mapped[str | None] = mapped_column(String(80), unique=True)


class Evidence(Row):
    """Immutable versioned JSON documents with separately queryable ownership."""

    account_id: Mapped[str] = mapped_column(ForeignKey("instagram_accounts.id"), index=True)
    job_id: Mapped[str | None] = mapped_column(Uuid(as_uuid=False), index=True)
    key: Mapped[str] = mapped_column(String(200))
    payload: Mapped[dict] = mapped_column(Doc)


def document(name, table, **columns):
    return type(
        name,
        (Evidence, Base),
        {
            "__tablename__": table,
            "__table_args__": (
                UniqueConstraint("account_id", "key"),
                ForeignKeyConstraint(
                    ["job_id", "account_id"], ["publishing_jobs.id", "publishing_jobs.account_id"]
                ),
            ),
            **columns,
        },
    )


Brand = document("Brand", "brand_profiles")
Style = document("Style", "style_profiles", version=mapped_column(Integer, nullable=False))
Reference = document("Reference", "reference_videos")
Analysis = document(
    "Analysis",
    "reference_analysis",
    reference_id=mapped_column(ForeignKey("reference_videos.id"), unique=True),
)
Trend = document("Trend", "trend_reports")
Idea = document(
    "Idea", "content_ideas", embedding=mapped_column(Vector(1536).with_variant(JSON, "sqlite"), nullable=True)
)
Brief = document("Brief", "creative_briefs")
Script = document("Script", "scripts")
Asset = document("Asset", "assets")
License = document(
    "License", "asset_licenses", asset_id=mapped_column(ForeignKey("assets.id"), nullable=False)
)
Manifest = document("Manifest", "editing_manifests")
Render = document("Render", "rendered_videos")
QA = document("QA", "qa_runs")
Check = document("Check", "qa_checks", qa_id=mapped_column(ForeignKey("qa_runs.id"), nullable=False))
Caption = document("Caption", "captions")
Hashtag = document("Hashtag", "hashtags")
Approval = document("Approval", "approval_requests")
Reel = document("Reel", "published_reels", remote_id=mapped_column(String(80), unique=True, nullable=False))
Insight = document("Insight", "instagram_insights")
Experiment = document("Experiment", "experiments")
Learning = document("Learning", "learning_recommendations")
Run = document("Run", "agent_runs")
Message = document("Message", "agent_messages")
Execution = document("Execution", "tool_executions")
Scheduled = document(
    "Scheduled",
    "scheduled_tasks",
    due=mapped_column(DateTime(timezone=True), index=True, nullable=False),
    done=mapped_column(Boolean, default=False),
)
Setting = document("Setting", "system_settings")
Audit = document("Audit", "audit_logs")
