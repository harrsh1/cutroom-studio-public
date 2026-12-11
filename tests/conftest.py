"""Integration tests create and drop only a fresh, randomly named SQL schema."""

from uuid import uuid4
import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url


@pytest.fixture(scope="session")
def infra(tmp_path_factory):
    from backend.app.config import settings
    from backend.app.db import engine
    from backend.app.security import redis, bootstrap
    from backend.app.integrations.storage import client
    from backend.app.db import session
    from alembic.config import Config
    from alembic import command

    before = settings()
    if before.environment == "production":
        pytest.fail("Tests require a local or test configuration")
    ctl = create_engine(before.database_url)
    ns = "test_" + uuid4().hex
    with ctl.begin() as conn:
        conn.execute(text(f'CREATE SCHEMA "{ns}"'))
    env = pytest.MonkeyPatch()
    url = make_url(before.database_url).update_query_dict({"options": f"-csearch_path={ns},public"})
    env.setenv("DATABASE_URL", url.render_as_string(hide_password=False))
    env.setenv("ENVIRONMENT", "test")
    env.setenv("S3_BUCKET", ns.replace("_", "-"))
    env.setenv("REDIS_URL", before.redis_url.rsplit("/", 1)[0] + "/14")
    for k, v in {
        "WIDTH": "360",
        "HEIGHT": "640",
        "FPS": "24",
        "RENDER_ENGINE": "ffmpeg",
        "ASSET_RIGHTS_RECORD": "TEST FIXTURE ONLY",
        "VISUAL_MODE": "mixed",
        "DURATION": "6",
        "INSTAGRAM_APP_ID": "fixture-id",
        "META_LOGIN_MODE": "instagram",
        "INSTAGRAM_APP_SECRET": "fixture-secret",
    }.items():
        env.setenv(k, v)
    settings.cache_clear()
    engine.cache_clear()
    try:
        # Alembic must not find a public version table from an existing local studio.
        with engine().begin() as conn:
            conn.execute(text("create table alembic_version (version_num varchar(32) primary key)"))
        command.upgrade(Config("alembic.ini"), "head")
        assert redis().ping()
        s3 = client()
        bucket = settings().s3_bucket
        s3.create_bucket(Bucket=bucket)
        with session() as s:
            bootstrap(s)
        yield ns
    finally:
        if "s3" in locals():
            for page in s3.get_paginator("list_objects_v2").paginate(Bucket=bucket):
                for obj in page.get("Contents", []):
                    s3.delete_object(Bucket=bucket, Key=obj["Key"])
            s3.delete_bucket(Bucket=bucket)
        engine().dispose()
        with ctl.begin() as conn:
            conn.execute(text(f'DROP SCHEMA "{ns}" CASCADE'))
        ctl.dispose()
        env.undo()
        settings.cache_clear()
        engine.cache_clear()
