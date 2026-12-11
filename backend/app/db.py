from datetime import datetime, timezone
from functools import lru_cache
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, DeclarativeBase
from .config import settings


def now():
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    pass


@lru_cache
def engine():
    return create_engine(settings().database_url, pool_pre_ping=True, hide_parameters=True)


def session():
    return Session(engine(), expire_on_commit=False)


def db():
    with session() as s:
        yield s
