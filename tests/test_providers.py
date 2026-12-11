"""Provider HTTP/SDK contracts: request shape and validation, not live model quality."""

import base64
import io
import json
import wave
from unittest.mock import Mock
import boto3
import pytest
from botocore.stub import Stubber
from backend.app.integrations.ai import AI, ProviderFailure
from backend.app.schemas import Review
from backend.app.config import settings
from backend.app.agents.scripting import script
from tests.fixtures_ai import CHECK, FixtureAI


@pytest.fixture
def ai(monkeypatch):
    cfg = settings()
    monkeypatch.setattr(cfg, "media_backend", "hosted")
    for k in ["openai_api_key", "runway_api_key", "gemini_api_key"]:
        monkeypatch.setattr(cfg, k, "simulated-test-key")
    return AI()


def test_tool_call_envelope_and_allowlist(ai, respx_mock):
    endpoint = respx_mock.post("https://api.openai.com/v1/chat/completions")

    def reply(tool):
        endpoint.respond(
            json={
                "choices": [
                    {
                        "message": {
                            "tool_calls": [{"function": {"name": tool, "arguments": json.dumps(CHECK)}}]
                        }
                    }
                ]
            }
        )

    reply("submit_result")
    assert ai.structured("review", "inspect", {}, Review).status == "PASS"
    body = json.loads(endpoint.calls.last.request.content)
    assert [t["function"]["name"] for t in body["tools"]] == ["submit_result"]
    reply("unknown_tool")
    with pytest.raises(ProviderFailure):
        ai.structured("review", "inspect", {}, Review)


def test_runway_schema_and_download(ai, respx_mock, tmp_path):
    start = respx_mock.post("https://api.dev.runwayml.com/v1/text_to_video").respond(
        json={"id": "fixture-task"}
    )
    respx_mock.get("https://api.dev.runwayml.com/v1/tasks/fixture-task").respond(
        json={"status": "SUCCEEDED", "output": ["https://example.org/test-clip"]}
    )
    out = respx_mock.get("https://example.org/test-clip").respond(content=b"fixture transport only")
    path = tmp_path / "clip"
    ai.video("Editorial paper scene", path)
    assert start.calls.last.request.headers["X-Runway-Version"] == "2024-11-06"
    assert json.loads(start.calls.last.request.content)["ratio"] == "720:1280"
    assert (
        path.read_bytes() == b"fixture transport only"
        and "Authorization" not in out.calls.last.request.headers
    )


def test_polly_pcm_to_wav(ai, monkeypatch, tmp_path):
    client = boto3.client(
        "polly", region_name="us-east-1", aws_access_key_id="test", aws_secret_access_key="test"
    )
    with Stubber(client) as stub:
        stub.add_response(
            "synthesize_speech",
            {"AudioStream": io.BytesIO(b"\0" * 32000), "ContentType": "audio/pcm"},
            {
                "Text": "test",
                "VoiceId": "Joanna",
                "Engine": "neural",
                "OutputFormat": "pcm",
                "SampleRate": "16000",
            },
        )
        monkeypatch.setattr(boto3, "client", lambda *a, **kw: client)
        path = tmp_path / "test.wav"
        ai.voice("test", path)
        with wave.open(str(path)) as f:
            assert f.getframerate() == f.getnframes() == 16000


def test_whisper_image_and_multimodal_transport(ai, respx_mock, tmp_path):
    respx_mock.post("https://api.openai.com/v1/images/generations").respond(
        json={"data": [{"b64_json": base64.b64encode(b"fixture image").decode()}]}
    )
    image = tmp_path / "fixture.png"
    ai.image("paper scene", image)
    assert image.read_bytes() == b"fixture image"
    audio = tmp_path / "test.mp3"
    audio.write_bytes(b"fixture audio")
    asr = respx_mock.post("https://api.openai.com/v1/audio/transcriptions").respond(
        json={"text": "fixture transcript", "segments": []}
    )
    assert (
        ai.transcribe(audio)["text"] == "fixture transcript"
        and b"whisper-1" in asr.calls.last.request.content
    )
    endpoint = respx_mock.post(
        f"https://generativelanguage.googleapis.com/v1beta/models/{ai.c.review_model}:generateContent"
    ).respond(json={"candidates": [{"content": {"parts": [{"text": json.dumps(CHECK)}]}}]})
    assert ai.watch("qa:10", audio, "inspect", {}, Review).status == "PASS"
    assert (
        json.loads(endpoint.calls.last.request.content)["contents"][0]["parts"][0]["inlineData"]["data"]
        == base64.b64encode(audio.read_bytes()).decode()
    )


def test_script_rejects_unretrieved_quote():
    from backend.app.schemas import Screenplay, Claim

    fx = FixtureAI()
    bad = fx.structured("script", "", {}, Screenplay)
    bad.claims = [
        Claim(
            statement="Unsupported claim",
            source_url="https://example.org",
            quote="Never present in source excerpts",
        )
    ]
    with pytest.raises(ValueError, match="citation"):
        script(Mock(structured=lambda *args: bad), {"research": {"sources": []}})
