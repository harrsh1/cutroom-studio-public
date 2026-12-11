import hashlib
import hmac
import secrets
from datetime import timedelta, timezone
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from cryptography.fernet import Fernet
from fastapi import Depends, HTTPException, Request
from redis import Redis
from sqlalchemy import select
from .config import settings
from .db import db, now
from .models import User, Account, Token
from .integrations.meta import Meta

ph = PasswordHasher()


def redis():
    return Redis.from_url(settings().redis_url, decode_responses=True, socket_timeout=5)


def opaque():
    return secrets.token_urlsafe(32)


def key(prefix, value):
    return prefix + ":" + hmac.new(settings().secret_key.encode(), value.encode(), hashlib.sha256).hexdigest()


def rate_limit(bucket, limit, window):
    count = redis().eval(
        "local n=redis.call('INCR',KEYS[1]); if n==1 then redis.call('EXPIRE',KEYS[1],ARGV[1]) end; return n",
        1,
        key("rate", bucket),
        window,
    )
    if count > limit:
        raise HTTPException(429, "Try again later")


def bootstrap(s):
    c = settings()
    if not s.scalar(select(User.id).where(User.username == c.admin_username)):
        s.add(User(username=c.admin_username, password_hash=ph.hash(c.admin_password)))
        s.commit()


def login(s, username, password):
    u = s.scalar(select(User).where(User.username == username))
    try:
        if not u or not ph.verify(u.password_hash, password):
            raise HTTPException(401, "Invalid credentials")
    except VerifyMismatchError:
        raise HTTPException(401, "Invalid credentials") from None
    sid = opaque()
    redis().setex(key("session", sid), 28800, u.id)
    return sid


def user(request: Request, s=Depends(db)):
    sid = request.cookies.get("studio", "")
    uid = redis().get(key("session", sid)) if sid else None
    u = s.get(User, uid) if uid else None
    if not u or u.role != "owner":
        raise HTTPException(401, "Sign in to your studio")
    return u


def owned(s, uid, aid, lock=False):
    stmt = select(Account).where(Account.id == aid, Account.owner_id == uid)
    account = s.scalar(stmt.with_for_update() if lock else stmt)
    if not account:
        raise HTTPException(404, "Account not found")
    return account


def seal(value):
    return Fernet(settings().token_key).encrypt(value.encode()).decode()


def token_for(s, account, meta=None):
    row = s.scalar(select(Token).where(Token.account_id == account.id).with_for_update())
    if not row or row.expires_at.replace(tzinfo=timezone.utc) <= now():
        raise PermissionError("Instagram authorization expired")
    unified = settings().meta_login_mode == "unified"
    if unified != ("instagram_basic" in row.permissions):
        raise PermissionError("Reconnect using the active Meta login configuration")
    value = Fernet(settings().token_key).decrypt(row.encrypted.encode()).decode()
    if not unified and row.expires_at.replace(tzinfo=timezone.utc) < now() + timedelta(days=6):
        refreshed = (meta or Meta()).refresh(value)
        value = refreshed["access_token"]
        row.encrypted = seal(value)
        row.expires_at = now() + timedelta(seconds=refreshed["expires_in"])
    return value
