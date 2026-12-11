# Three local space Reels

The catalog in `episodes.py` defines the factual citations, creative treatments, narration and hypotheses. `prepare` fetches and verifies the actual NASA text, retrieves public archive download counts for context, and produces offline voice and music. `art.py` draws all three original animated illustrations. `render` encodes the candidates. `qa` independently decodes them for nine evidence checks; `qa --review` runs Gemma on each clip's sampled frames and full audio. `deliver` only copies candidates whose exact SHA-256 received ten passes.

```powershell
.\.venv\Scripts\python -m productions.space_shorts.prepare
.\.venv\Scripts\python -m productions.space_shorts.render
.\.venv\Scripts\python -m productions.space_shorts.qa
.\.venv\Scripts\python -m productions.space_shorts.qa --review
.\.venv\Scripts\python -m productions.space_shorts.deliver
```

Requires the configured local media environment and Windows English OCR (`winsdk`), as for the first local production. This workflow never calls Instagram.
