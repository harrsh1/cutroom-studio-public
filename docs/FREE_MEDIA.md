# Local media without metered provider APIs

This profile uses your CPU/GPU and disk. The model weights total about **8.8 GB** (8.2 GiB). Download once; inference thereafter uses local files. OpenAI still handles the creative text work and embeddings. Meta OAuth still requires an app you own and explicit authorization of a professional Instagram account. Neither credential is synthesized by the installer.

| Job | Local component | Reference |
|---|---|---|
| Narration | Full-precision Kokoro-82M v1.0, `af_heart`, 24 kHz mono | [Model and licence](https://huggingface.co/hexgrad/Kokoro-82M), [ONNX runtime and voice pack](https://github.com/thewh1teagle/kokoro-onnx/releases/tag/model-files-v1.0) |
| Transcription | faster-whisper, Whisper base.en, CPU INT8 | [Weights](https://huggingface.co/Systran/faster-whisper-base.en) |
| Original stills and video | Wan2.1-T2V-1.3B, quantized transformer and UMT5, matching VAE, stable-diffusion.cpp | [Model and licence](https://huggingface.co/Wan-AI/Wan2.1-T2V-1.3B), [runtime](https://github.com/leejet/stable-diffusion.cpp) |
| Style and editorial review | Gemma 4 E2B with its audio/vision projector, llama.cpp | [Model and licence](https://huggingface.co/google/gemma-4-E2B-it), [GGUF files](https://huggingface.co/ggml-org/gemma-4-E2B-it-GGUF) |
| Edit, score, storage | FFmpeg; procedural score/accents; SeaweedFS, PostgreSQL, Redis and Celery | Local services; no S3 subscription or stock-music subscription. |

**On this installation:** the Kokoro, Whisper, Wan and Gemma weight files were downloaded and digest-verified. The [completed local Reel](../exports/falling-together/falling-together.mp4) used original procedural animation, real Kokoro narration, Whisper transcription, and Gemma audiovisual review. Its [ten-check report](../exports/falling-together/evidence/qa.json) is bound to the delivered file's SHA-256. It is separate from the reduced-resolution Wan model smoke test below.

The separate Wan smoke run generated a still and moving clip on this GPU and completed the narrated MP4/Whisper/Gemma path using only local models. Its [report](../.runtime/free-evidence/report.json) is an inference check, not an editorial endorsement of its deliberately tiny test visuals. To resume the mux/review after generating those assets, use `scripts/check_free_media.py --reuse-visuals`.

## Windows

From an existing local install:

```powershell
.\scripts\install-free-media.ps1
.\scripts\stop-local.ps1 -AppsOnly
.\scripts\start-local.ps1
```

The installer downloads pinned runtimes and verifies SHA-256 for every model file. Interrupted model transfers resume by range. It updates the local media configuration without changing your login, encryption keys, OpenAI credential or Instagram credentials. A fresh `install-local.ps1` also performs this setup. Run one production worker per laptop GPU.

**To hear it:** open **Settings → Local narration preview**. Regenerate the sample after changing `LOCAL_VOICE` or `LOCAL_VOICE_SPEED` with `.\.venv\Scripts\python scripts/free_profile.py --sample`. This synthesizes original speech and independently checks the result with offline Whisper. The WAV is under `.runtime/models/samples/`. `af_heart` is a high-quality US English voice; `bf_emma` is a British English option in the same pack. The supplied speech/ASR profile is English.

**Real offline smoke test:** `.\.venv\Scripts\python scripts/check_free_media.py` generates a still, short clip, narrated MP4, transcript, reference analysis and a QA assessment under `.runtime/free-evidence/`. The smoke test uses a reduced resolution, frame count and iteration count. A model judgement of WARNING or FAIL is a valid observation and never grants a publishing approval.

## Operational details

- The visual generator uses fixed native command arguments, CPU offload and a VRAM budget. Tune `LOCAL_VIDEO_WIDTH`, `LOCAL_VIDEO_HEIGHT`, `LOCAL_VIDEO_STEPS` and `LOCAL_VIDEO_FRAMES` to the hardware. The final master remains at the configured output resolution. Optional device selection: `LOCAL_REVIEW_DEVICE=Vulkan0`, `LOCAL_DIFFUSION_BACKEND=te=cpu,diffusion=vulkan0,vae=vulkan0`. Device names come from the installed binaries' `--list-devices`.
- The reviewer starts a temporary, authenticated loopback-only inference process. It receives time-labelled sampled frames across the cut and the audio track in contiguous segments. Samples do not establish what happened between frames. The ten checks and signed-approval requirements are unchanged. No local model failure is retried through a hosted provider.
- Local assets record actual model/voice attribution. The model licences do not establish that a third-party music track or user-supplied reference is cleared for use.
- To deploy on Linux, install `requirements-local.txt`, run `python scripts/free_models.py --root .runtime/models`, and use the Compose `free-studio` build (includes CPU-native `sd-cli` and `llama-server`). The API and production worker mount `.runtime/models` read-only. Use native GPU-enabled builds for faster rendering. Do not set Linux executable paths to Windows `.exe` files. CPU and GPU latency differ; measure the buffer before live scheduling.

## Publishing from your own hardware

Instagram cannot fetch `127.0.0.1`. A free DNS hostname that you control (for example a dynamic DNS subdomain), a publicly reachable server and HTTPS are sufficient; a paid storage account is not required. DNS registration, network reachability and Meta app authorization belong to the operator.

For Compose, use the bundled private SeaweedFS service:

```sh
docker compose -f docker-compose.yml -f docker-compose.storage.yml config --quiet
docker compose -f docker-compose.yml -f docker-compose.storage.yml up -d --build
```

Set `STUDIO_HOST` to your hostname, `ORIGIN=https://<hostname>`, `S3_ENDPOINT=http://storage:8333`, `S3_PUBLIC_ENDPOINT=https://<hostname>`, `S3_BUCKET=cutroom` and unique `S3_ACCESS_KEY`/`S3_SECRET_KEY` values. Caddy terminates HTTPS and proxies only signed object GET/HEAD paths to SeaweedFS, which validates the signature. Storage admin and listing endpoints have no public listener. Register `https://<hostname>/api/oauth/callback` in your own Meta app. The production guide covers backups and release verification.

On native Windows the same `docker/Caddyfile.storage` defaults to the existing local API and object-store ports. The studio remains bound to loopback until you deliberately configure public ingress. A network behind carrier-grade NAT needs a reachable ingress/tunnel with a stable HTTPS hostname.
