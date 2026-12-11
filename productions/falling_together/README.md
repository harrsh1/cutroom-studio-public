# Falling Together — local production source

This is a one-off local render, separate from Instagram authorization and the release queue. Outputs and ten-check evidence are written to `exports/falling-together/`. The large intermediate picture and audio stems stay under `.runtime/falling-together/`.

From the repository root on Windows, using the installed free-media environment:

```powershell
.\.venv\Scripts\python -m pip install winsdk==1.0.0b10
.\.venv\Scripts\python -m productions.falling_together.research
.\.venv\Scripts\python -m productions.falling_together.audio
.\.venv\Scripts\python -m productions.falling_together.render
.\.venv\Scripts\python -m productions.falling_together.verify
.\.venv\Scripts\python -m productions.falling_together.model_review
```

`verify` decodes the actual candidate, reads its burned-in words using Windows English OCR, transcribes its final audio with local Whisper, compares frame cuts and measurements, and emits nine independent results. `model_review` runs the local Gemma audiovisual assessment. Inspect the decoded filmstrip, transcript and model evidence before recording the final editorial decision with `verify --digest <candidate SHA-256> --decision PASS|FAIL --note "<specific observations>"`. A failed prior check, mismatched hash, or blocking model result prevents acceptance. Run `delivery` after a passing local export to write the manifest and delivery note.

Research is live and rankings can change. The as-produced rankings, source quotations and timestamps belong to the exported report. The five scenes are original, programmatically drawn animation; the reference samples are research material only.
