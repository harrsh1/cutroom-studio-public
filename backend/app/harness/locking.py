import hashlib
from contextlib import contextmanager
from sqlalchemy import text
from ..db import engine


@contextmanager
def exclusive(identity):
    """Session advisory lock survives stage commits; PostgreSQL releases it on disconnect."""
    number = int.from_bytes(hashlib.sha256(identity.encode()).digest()[:8], "big", signed=True)
    with engine().connect() as conn:
        locked = conn.scalar(text("SELECT pg_try_advisory_lock(:n)"), {"n": number})
        conn.commit()
        try:
            yield locked
        finally:
            if locked:
                conn.execute(text("SELECT pg_advisory_unlock(:n)"), {"n": number})
                conn.commit()
