"""Build a source-only distribution from an allowlist; exclude all local secrets."""

from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED

root = Path(__file__).resolve().parents[1]
directories = [
    "backend",
    "frontend/src",
    "frontend/video",
    "docker",
    "docs",
    "migrations",
    "productions",
    "scripts",
    "tests",
    "video_engine",
]
files = [
    ".env.example",
    ".gitattributes",
    ".gitignore",
    ".dockerignore",
    "README.md",
    "requirements.txt",
    "requirements-test.txt",
    "requirements-local.txt",
    "constraints.txt",
    "alembic.ini",
    "pytest.ini",
    "docker-compose.yml",
    "docker-compose.storage.yml",
    "frontend/index.html",
    "frontend/package.json",
    "frontend/package-lock.json",
    "frontend/tsconfig.json",
    "frontend/vite.config.ts",
    "frontend/render.mjs",
    "frontend/smoke.mjs",
    "youtube_automation/README.md",
    "youtube_automation/config.example.json",
    "youtube_automation/requirements.txt",
    "youtube_automation/youtube.cmd",
    "youtube_automation/enable-autostart.ps1",
    "youtube_automation/inbox/.gitkeep",
]
paths = [root / f for f in files if not f.startswith("youtube_automation/") or (root / "youtube_automation").is_dir()]
paths.extend((root / "youtube_automation").glob("*.py"))
for dirname in directories:
    paths.extend(
        p
        for p in (root / dirname).rglob("*")
        if p.is_file()
        and "__pycache__" not in p.parts
        and (
            p.name in {"Caddyfile.storage","Caddyfile.tunnel"}
            or p.suffix.lower()
            in {".py", ".ps1", ".md", ".txt", ".sql", ".sh", ".tsx", ".ts", ".mjs", ".css", ""}
        )
    )
dist = root / "dist"
dist.mkdir(exist_ok=True)
out = dist / "cutroom-source.zip"
with ZipFile(out, "w", ZIP_DEFLATED) as archive:
    for item in sorted(set(paths)):
        archive.write(item, "cutroom/" + item.relative_to(root).as_posix())
with ZipFile(out) as archive:
    assert archive.testzip() is None
    assert not any(Path(n).name == ".env" or ".runtime/" in n for n in archive.namelist())
    print(f"{out.name}: {len(archive.namelist())} files, {out.stat().st_size:,} bytes")
