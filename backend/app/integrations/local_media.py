"""Local inference only. No API keys, model downloads or hosted fallback at runtime."""

from functools import lru_cache
from pathlib import Path
import secrets
from shutil import which
import wave

import numpy as np

from video_engine.media import ff, run

WAN = "Wan2.1-T2V-1.3B / Q4_K_M"
KOKORO = "Kokoro-82M v1.0 / ONNX FP32"
WAN_RIGHTS = "Wan-AI/Wan2.1-T2V-1.3B (Apache-2.0): https://huggingface.co/Wan-AI/Wan2.1-T2V-1.3B"
KOKORO_RIGHTS = "hexgrad/Kokoro-82M (Apache-2.0): https://huggingface.co/hexgrad/Kokoro-82M"


def installed(c):
    root = c.local_model_dir
    from .local_review import MODEL, PROJECTOR

    def files(folder, *names):
        return all((root / folder / n).is_file() and (root / folder / n).stat().st_size > 0 for n in names)

    return {
        "Kokoro voice files": files("kokoro", "kokoro-v1.0.onnx", "voices-v1.0.bin"),
        "Whisper model files": files("asr", "model.bin", "config.json", "tokenizer.json", "vocabulary.txt"),
        "Wan runtime and files": bool(which(c.diffusion_cli))
        and files("video", "wan.gguf", "umt5.gguf", "vae.safetensors"),
        "Gemma runtime and files": bool(which(c.reviewer_cli)) and files("review", MODEL, PROJECTOR),
    }


@lru_cache(maxsize=1)
def _synth(root):
    if not all((root / n).is_file() for n in ("kokoro-v1.0.onnx", "voices-v1.0.bin")):
        raise ValueError("Local Kokoro weights missing; run the free-media installer")
    from kokoro_onnx import Kokoro

    return Kokoro(str(root / "kokoro-v1.0.onnx"), str(root / "voices-v1.0.bin"))


def narrate(c, text, path):
    engine = _synth(c.local_model_dir.resolve() / "kokoro")
    if c.local_voice not in engine.get_voices():
        raise ValueError("Unknown local Kokoro voice")
    samples, rate = engine.create(
        text,
        voice=c.local_voice,
        speed=c.local_voice_speed,
        lang="en-gb" if c.local_voice.startswith("b") else "en-us",
    )
    if len(samples) < rate // 8 or not np.isfinite(samples).all() or np.max(np.abs(samples)) < 0.001:
        raise ValueError("Local speech engine returned no usable audio")
    with wave.open(str(path), "wb") as out:
        out.setparams((1, 2, rate, 0, "NONE", "not compressed"))
        out.writeframes((np.clip(samples, -1, 1) * 32767).astype("<i2").tobytes())


@lru_cache(maxsize=1)
def _asr(root):
    if not all(
        (root / n).is_file() for n in ("model.bin", "config.json", "tokenizer.json", "vocabulary.txt")
    ):
        raise ValueError("Local Whisper weights missing; run the free-media installer")
    from faster_whisper import WhisperModel

    return WhisperModel(
        str(root), device="cpu", compute_type="int8", cpu_threads=4, num_workers=1, local_files_only=True
    )


def transcribe(c, path):
    segments, info = _asr(c.local_model_dir.resolve() / "asr").transcribe(
        str(path), language="en", beam_size=3
    )
    rows = [{"start": s.start, "end": s.end, "text": s.text.strip()} for s in segments]
    return {
        "text": " ".join(s["text"] for s in rows),
        "language": info.language,
        "segments": rows,
        "provider": "local/faster-whisper-base.en",
    }


def visual(c, prompt, output, moving):
    from tempfile import TemporaryDirectory

    root = c.local_model_dir.resolve() / "video"
    if not all((root / n).is_file() for n in ("wan.gguf", "umt5.gguf", "vae.safetensors")):
        raise ValueError("Local Wan weights missing; run the free-media installer")
    with TemporaryDirectory() as tmp:
        clip = Path(tmp) / "generated.avi"
        # Neutralize model-specific adapter/control syntax in creative text.
        clean = prompt.replace("<", "(").replace(">", ")").replace("\x00", " ")[:1500]
        run(
            [
                c.diffusion_cli,
                "-M",
                "vid_gen",
                "--diffusion-model",
                root / "wan.gguf",
                "--t5xxl",
                root / "umt5.gguf",
                "--vae",
                root / "vae.safetensors",
                "-p",
                clean,
                "-n",
                "watermark, subtitles, text, distorted shapes, flicker",
                "--sampling-method",
                "euler",
                "--cfg-scale",
                "6",
                "--flow-shift",
                "3",
                "--steps",
                str(c.local_video_steps),
                "-W",
                str(c.local_video_width),
                "-H",
                str(c.local_video_height),
                "--video-frames",
                str(c.local_video_frames if moving else 5),
                "--fps",
                "16",
                "--offload-to-cpu",
                "--max-vram",
                "4",
                "--max-ram",
                "3",
                "--mmap",
                "--vae-tiling",
                "--vae-tile-size",
                "256x256",
                *(["--backend", c.local_diffusion_backend] if c.local_diffusion_backend else []),
                "-t",
                "4",
                "-s",
                str(secrets.randbelow(2**31)),
                "-o",
                clip,
            ],
            timeout=1200,
        )
        args = (
            ["-an", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-movflags", "+faststart"]
            if moving
            else ["-frames:v", "1"]
        )
        ff(["-i", clip, *args, output])
