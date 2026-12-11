"""Install pinned local model weights using resumable, digest-verified downloads."""

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import hashlib
from pathlib import Path
import time
import requests

HF = "https://huggingface.co/"
KOKORO = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/"
WHISPER = HF + "Systran/faster-whisper-base.en/resolve/3d3d5dee26484f91867d81cb899cfcf72b96be6c/"
GEMMA = HF + "ggml-org/gemma-4-E2B-it-GGUF/resolve/2a8538c2e2d4687953a86c422c7c623cfd022880/"
FILES = {
    "voice": [
        (
            "kokoro/kokoro-v1.0.onnx",
            KOKORO + "kokoro-v1.0.onnx",
            325532387,
            "7d5df8ecf7d4b1878015a32686053fd0eebe2bc377234608764cc0ef3636a6c5",
        ),
        (
            "kokoro/voices-v1.0.bin",
            KOKORO + "voices-v1.0.bin",
            28214398,
            "bca610b8308e8d99f32e6fe4197e7ec01679264efed0cac9140fe9c29f1fbf7d",
        ),
        (
            "asr/model.bin",
            WHISPER + "model.bin",
            145216508,
            "2a166925539a16005f14ff328359f9b9adb9dc4fb631bb3b227526862e93e2ef",
        ),
        (
            "asr/config.json",
            WHISPER + "config.json",
            2227,
            "f3bc3821e9fc76a27bae538e11ae5b677dcdd352b4600429ce7951d398569aeb",
        ),
        (
            "asr/tokenizer.json",
            WHISPER + "tokenizer.json",
            2128466,
            "929c5252409436dce1b38a75d1abbcb5e132d170d8e324e4e04ed915fa2d22df",
        ),
        (
            "asr/vocabulary.txt",
            WHISPER + "vocabulary.txt",
            422309,
            "ff77588746d3a2595d32ab5b69ffd7b95ce2441ac57533cb66fc3eb575a115cf",
        ),
    ],
    "review": [
        (
            "review/gemma-4-E2B-it-Q4_0.gguf",
            GEMMA + "gemma-4-E2B-it-Q4_0.gguf",
            2841481184,
            "8e30dff3ac4c8434c49a7036fa15564bdbb6044e42bf04550bf1a096ad7e6a52",
        ),
        (
            "review/mmproj-gemma-4-E2B-it-Q8_0.gguf",
            GEMMA + "mmproj-gemma-4-E2B-it-Q8_0.gguf",
            557368096,
            "042cc2561806cd3b5cb5efb25cab76911e3100c43cc09d854904f921924b1429",
        ),
    ],
    "visuals": [
        (
            "video/wan.gguf",
            HF
            + "samuelchristlie/Wan2.1-T2V-1.3B-GGUF/resolve/5a512b15fc35d1b67a074cfe55a591be9e9ef9b5/Wan2.1-T2V-1.3B-Q4_K_M.gguf",
            982716640,
            "1e22a68152e6c4432524c61c78185efa35e6b305483ceb5fe238b2d51964cea7",
        ),
        (
            "video/vae.safetensors",
            HF
            + "Comfy-Org/Wan_2.1_ComfyUI_repackaged/resolve/d6258323e18f14c60d37899da97ca555f3118259/split_files/vae/wan_2.1_vae.safetensors",
            253815318,
            "2fc39d31359a4b0a64f55876d8ff7fa8d780956ae2cb13463b0223e15148976b",
        ),
        (
            "video/umt5.gguf",
            HF
            + "city96/umt5-xxl-encoder-gguf/resolve/b535255bee98c2b0a59ea7c0ae2dcd0c6657b3b7/umt5-xxl-encoder-Q4_K_M.gguf",
            3655145312,
            "17cf97a5bbbc60a646d6105b832b6f657ce904a8a1ad970e4b59df0c67584a40",
        ),
    ],
}


def sha(path):
    out = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(2**20), b""):
            out.update(block)
    return out.hexdigest()


def install(root, item, workers):
    name, url, size, expected = item
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists() and path.stat().st_size == size and sha(path) == expected:
        return
    print("Installing", name, flush=True)
    part = path.with_name(path.name + ".part")
    journal = part.with_suffix(".ranges")
    chunk = 2 * 1024 * 1024
    if not part.exists():
        prefix = 0
        if path.is_file() and path.stat().st_size < size:
            prefix = path.stat().st_size // chunk
            path.rename(part)
        with part.open("ab") as f:
            f.truncate(size)
        journal.write_text("".join(f"{i}\n" for i in range(prefix)))
    done = set(int(x) for x in journal.read_text().splitlines()) if journal.exists() else set()

    def fetch(i):
        start = i * chunk
        end = min(start + chunk, size) - 1
        for attempt in range(4):
            try:
                with requests.get(
                    url,
                    headers={"Range": f"bytes={start}-{end}", "Accept-Encoding": "identity"},
                    stream=True,
                    timeout=(20, 90),
                ) as r:
                    r.raise_for_status()
                    if not (
                        (
                            r.status_code == 206
                            and r.headers.get("Content-Range") == f"bytes {start}-{end}/{size}"
                        )
                        or (start == 0 and end + 1 == size and r.status_code == 200)
                    ):
                        raise ValueError("Remote range mismatch")
                    data = r.content
                    if len(data) != end - start + 1:
                        raise ValueError("Incomplete model range")
                with part.open("r+b") as out:
                    out.seek(start)
                    out.write(data)
                return i
            except (requests.RequestException, ValueError):
                if attempt == 3:
                    raise
                time.sleep(1 + attempt * 2)

    with ThreadPoolExecutor(max_workers=workers) as pool, journal.open("a") as log:
        jobs = [pool.submit(fetch, i) for i in range((size + chunk - 1) // chunk) if i not in done]
        try:
            for job in as_completed(jobs):
                log.write(f"{job.result()}\n")
                log.flush()
        except BaseException:
            for job in jobs:
                job.cancel()
            raise
    if sha(part) != expected:
        journal.unlink(missing_ok=True)
        raise RuntimeError(f"SHA-256 mismatch: {name}")
    part.replace(path)
    journal.unlink(missing_ok=True)
    print("Verified", name, flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--group", choices=[*FILES, "all"], default="all")
    p.add_argument("--root", type=Path, default=Path(".runtime/models"))
    p.add_argument("--workers", type=int, choices=range(1, 17), default=8)
    a = p.parse_args()
    for group in FILES if a.group == "all" else [a.group]:
        for entry in FILES[group]:
            install(a.root, entry, a.workers)
