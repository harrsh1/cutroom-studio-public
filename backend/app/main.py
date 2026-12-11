from contextlib import asynccontextmanager
from pathlib import Path
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text
from .api import api
from .release_api import releases
from .config import settings
from .db import session
from .security import bootstrap, redis
from .monitoring import configure


@asynccontextmanager
async def lifespan(app):
    configure()
    with session() as s:
        bootstrap(s)
    yield


app = FastAPI(title="Cutroom Studio API", version="1.0", lifespan=lifespan, docs_url=None, redoc_url=None)


@app.middleware("http")
async def boundary(request: Request, call_next):
    c = settings()
    if request.url.path.startswith("/api/") and request.method not in {"GET", "OPTIONS", "HEAD"}:
        if request.url.path != "/api/oauth/deauthorize" and (
            request.headers.get("origin") != c.origin or request.headers.get("x-studio-request") != "1"
        ):
            return JSONResponse({"detail": "Invalid request origin"}, 403)
        size = request.headers.get("content-length")
        if size is None:
            return JSONResponse({"detail": "Content-Length required"}, 411)
        maximum = (c.upload_mb + 1) * 1024**2 if request.url.path.endswith("/references") else 32768
        if not size.isdigit() or int(size) > maximum:
            return JSONResponse({"detail": "Request too large"}, 413)
    r = await call_next(request)
    r.headers.update(
        {"X-Content-Type-Options": "nosniff", "Referrer-Policy": "no-referrer", "X-Frame-Options": "DENY"}
    )
    if request.url.path.startswith("/api/"):
        r.headers["Cache-Control"] = "no-store"
    return r


@app.get("/api/health")
def health():
    with session() as s:
        s.execute(text("select 1"))
    return {"database": "ready", "redis": "ready" if redis().ping() else "unavailable"}


app.include_router(api)
app.include_router(releases)
dist = Path(__file__).resolve().parents[2] / "frontend" / "dist"
if dist.is_dir():
    app.mount("/", StaticFiles(directory=dist, html=True), name="studio")
