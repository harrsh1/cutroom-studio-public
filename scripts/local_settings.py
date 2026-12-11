"""One-time local Windows bootstrap. Credentials stay in the ignored .env."""

import base64
import os
from pathlib import Path
import secrets

if Path(".env").exists():
    raise SystemExit("Existing .env was left untouched")
password = secrets.token_urlsafe(30)
broker = secrets.token_urlsafe(30)
values = dict(
    ENVIRONMENT="local",
    MEDIA_BACKEND="local",
    LOCAL_MODEL_DIR=".runtime/models",
    LOCAL_VOICE="af_heart",
    RENDER_ENGINE="ffmpeg",
    ORIGIN="http://127.0.0.1:8080",
    ADMIN_USERNAME="producer",
    ADMIN_PASSWORD=secrets.token_urlsafe(20),
    SECRET_KEY=secrets.token_urlsafe(48),
    TOKEN_KEY=base64.urlsafe_b64encode(os.urandom(32)).decode(),
    POSTGRES_PASSWORD=password,
    REDIS_PASSWORD=broker,
    DATABASE_URL=f"postgresql+psycopg://studio:{password}@127.0.0.1:55432/postgres",
    REDIS_URL=f"redis://:{broker}@127.0.0.1:56379/0",
    S3_ENDPOINT="http://127.0.0.1:59000",
    S3_ACCESS_KEY="local-development",
    S3_SECRET_KEY=secrets.token_urlsafe(30),
    FFMPEG=str(Path(".runtime/tools/node_modules/ffmpeg-static/ffmpeg.exe").resolve()).replace("\\", "/"),
    FFPROBE=str(
        Path(".runtime/tools/node_modules/ffprobe-static/bin/win32/x64/ffprobe.exe").resolve()
    ).replace("\\", "/"),
    CHROME_BINARY="C:/Program Files/Google/Chrome/Application/chrome.exe",
)
Path(".env").write_text("\n".join(f"{k}='{v}'" for k, v in values.items()) + "\n", encoding="utf8")
