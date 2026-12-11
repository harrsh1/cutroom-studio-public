"""Enable the local media profile without replacing any operator credentials."""

import argparse
from pathlib import Path
import sys
from dotenv import dotenv_values, set_key

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def configure():
    env = ROOT / ".env"
    if dotenv_values(env).get("ENVIRONMENT") != "local":
        raise SystemExit("This configuration command is only for the native local studio")
    values = {
        "MEDIA_BACKEND": "local",
        "RENDER_ENGINE": "ffmpeg",
        "LOCAL_VOICE": "af_heart",
        "LOCAL_MODEL_DIR": (ROOT / ".runtime/models").as_posix(),
        "DIFFUSION_CLI": (ROOT / ".runtime/diffusion/sd-cli.exe").as_posix(),
        "REVIEWER_CLI": (ROOT / ".runtime/llama/llama-server.exe").as_posix(),
    }
    for k, v in values.items():
        set_key(str(env), k, v)


def sample():
    from backend.app.config import settings
    from backend.app.integrations.ai import AI

    c = settings()
    if c.media_backend != "local":
        raise SystemExit("Select the local media backend first")
    c.voice_sample.parent.mkdir(parents=True, exist_ok=True)
    path = c.voice_sample.with_suffix(".tmp.wav")
    ai = AI()
    ai.voice(
        "Look closely. A circle of light moves across the paper. This voice was created right here in the studio.",
        path,
    )
    speech = ai.transcribe(path)["text"]
    if not {"light", "paper", "studio"}.issubset(
        set(speech.lower().replace(".", "").replace(",", "").split())
    ):
        raise RuntimeError("Independent local transcription did not match the sample: " + speech)
    path.replace(c.voice_sample)
    print("Verified narration:", c.voice_sample)
    print("Local Whisper heard:", speech)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sample", action="store_true")
    parser.add_argument("--configure", action="store_true")
    args = parser.parse_args()
    if args.configure:
        configure()
    if args.sample:
        sample()
