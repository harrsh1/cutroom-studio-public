import httpx
import pytest
from backend.app.config import settings
from backend.app.integrations.ai import AI
from backend.app.integrations.local_review import review
from backend.app.schemas import Review


@pytest.mark.parametrize("op", ["image", "video", "voice", "transcribe", "watch"])
def test_missing_local_model_never_falls_back_to_hosted(op, tmp_path, monkeypatch):
    c = settings()
    monkeypatch.setattr(c, "media_backend", "local")
    monkeypatch.setattr(c, "local_model_dir", tmp_path)

    def network(*args, **kwargs):
        pytest.fail("Local media attempted to contact a hosted service")

    monkeypatch.setattr(httpx, "request", network)
    import boto3

    monkeypatch.setattr(boto3, "client", network)
    ai = AI()
    path = tmp_path / "media"
    args = {
        "image": ("circle", path),
        "video": ("circle", path),
        "voice": ("circle", path),
        "transcribe": (path,),
        "watch": ("qa:10", path, "review", {}, Review),
    }
    with pytest.raises((ValueError, RuntimeError, FileNotFoundError, OSError)):
        getattr(ai, op)(*args[op])


def test_reviewer_contract_rejects_invalid_evidence(tmp_path, monkeypatch):
    import json
    import backend.app.integrations.local_review as mod
    from pydantic import ValidationError

    parts = [
        {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64,fixture"}},
        {"type": "input_audio", "input_audio": {"format": "wav", "data": "fixture"}},
    ]
    monkeypatch.setattr(mod, "media_evidence", lambda *a: parts.copy())

    def handler(req):
        data = json.loads(req.content)
        assert data["messages"][0]["content"][:2] == parts
        assert data["response_format"]["json_schema"]["schema"] == Review.model_json_schema()
        return httpx.Response(200, json={"choices": [{"message": {"content": '{"status":"PASS"}'}}]})

    with httpx.Client(transport=httpx.MockTransport(handler), base_url="http://127.0.0.1") as client:
        with pytest.raises(ValidationError):
            review(client, tmp_path / "test.mp4", "Judge the final cut", {}, Review)


@pytest.mark.render
def test_visual_sampling_handles_audio_longer_than_picture(tmp_path):
    import base64
    import io
    import wave
    from backend.app.integrations.local_review import media_evidence
    from video_engine.media import ff

    path = tmp_path / "audio-tail.mp4"
    ff(
        [
            "-f",
            "lavfi",
            "-i",
            "testsrc2=s=90x160:r=12:d=0.6",
            "-f",
            "lavfi",
            "-i",
            "sine=f=220:d=2.3",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            path,
        ]
    )
    parts = media_evidence(path, tmp_path)
    assert any(p["type"] == "image_url" for p in parts)
    aud = next(p["input_audio"]["data"] for p in parts if p["type"] == "input_audio")
    with wave.open(io.BytesIO(base64.b64decode(aud))) as actual:
        assert actual.getnframes() / actual.getframerate() > 2
