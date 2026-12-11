import math
import shutil
import wave
import numpy as np
from ..config import settings
from ..integrations.storage import store
from ..integrations.local_media import KOKORO, WAN, KOKORO_RIGHTS, WAN_RIGHTS
from video_engine.media import duration


def score(path, seconds, seed):
    """Original, procedurally composed soft underscore, deterministic per job."""
    rng = np.random.default_rng(seed)
    rate = 24000
    t = np.arange(int(seconds * rate)) / rate
    root = rng.choice([130.81, 146.83, 164.81])
    note = rng.choice([1, 1.25, 1.5, 2], size=math.ceil(seconds / 0.75) + 1)
    env = np.sin(np.pi * (t % 0.75) / 0.75) ** 2
    data = 0.09 * env * np.sin(2 * np.pi * root * note[(t / 0.75).astype(int)] * (t % 0.75))
    with wave.open(str(path), "wb") as out:
        out.setparams((1, 2, rate, 0, "NONE", "not compressed"))
        out.writeframes((data * 32767).astype("<i2").tobytes())


def accents(path, durations, seed):
    rng = np.random.default_rng(seed)
    rate = 24000
    mix = np.zeros(math.ceil((sum(durations) + 1) * rate))
    for edge in np.cumsum(durations)[:-1]:
        t = np.arange(int(rate * 0.12)) / rate
        tick = np.sin(2 * np.pi * (520 * t - 300 * t * t)) * np.exp(-48 * t)
        tick += rng.normal(0, 0.20, len(t)) * np.exp(-36 * t)
        i = int(edge * rate)
        mix[i : i + len(tick)] = tick * 0.09
    with wave.open(str(path), "wb") as out:
        out.setparams((1, 2, rate, 0, "NONE", "not compressed"))
        out.writeframes((mix * 32767).astype("<i2").tobytes())


def produce(ai, aid, script, brief, work, seed, persist, prior):
    c = settings()
    local = c.media_backend == "local"
    if not local and not c.asset_rights_record:
        raise ValueError("Set ASSET_RIGHTS_RECORD to the applicable commercial usage agreement")
    assets = []

    def make(key, path, mime, origin, rights, generator, details):
        if key in prior:
            return prior[key]
        generator()
        item = {**store(aid, path, mime), "origin": origin, "rights": rights, **details}
        if mime == "audio/wav":
            item["duration"] = duration(path)
        persist(key, item)
        return item

    for i, scene in enumerate(script["scenes"]):
        video = c.visual_mode == "video" or c.visual_mode == "mixed" and i % 2 == 0
        visual = work / ("visual.mp4" if video else "visual.png")
        prompt = (
            "Original vertical editorial illustration, no text, no logos. "
            + brief["visual_style"]
            + ". "
            + scene["visual"]
        )
        image = make(
            f"visual:{i}",
            visual,
            "video/mp4" if video else "image/png",
            WAN if local else c.video_model if video else c.image_model,
            WAN_RIGHTS if local else c.asset_rights_record,
            lambda: (ai.video if video else ai.image)(prompt, visual),
            {"prompt": prompt},
        )
        voice = work / "voice.wav"
        narration = make(
            f"voice:{i}",
            voice,
            "audio/wav",
            KOKORO if local else "Amazon Polly / " + c.tts_model,
            KOKORO_RIGHTS if local else c.asset_rights_record,
            lambda: ai.voice(scene["narration"], voice),
            {"voice": c.local_voice if local else c.tts_voice, "text": scene["narration"]},
        )
        assets.append({"visual": image, "voice": narration})
    music = work / "score.wav"
    if c.music_file and not c.music_license:
        raise ValueError("Licensed music requires MUSIC_LICENSE")
    item = make(
        "score",
        music,
        "audio/wav",
        "configured WAV" if c.music_file else "Cutroom procedural score v1",
        c.music_license if c.music_file else "Original composition generated for this production",
        lambda: (
            shutil.copyfile(c.music_file, music)
            if c.music_file
            else score(music, sum(x["voice"]["duration"] for x in assets) + 4, seed)
        ),
        {"seed": seed},
    )
    effects = work / "accents.wav"
    times = [(math.ceil(x["voice"]["duration"] * c.fps) + 2) / c.fps for x in assets]
    fx = make(
        "accents",
        effects,
        "audio/wav",
        "Cutroom synthesized transition accents",
        "Original generated sound design",
        lambda: accents(effects, times, seed),
        {"seed": seed},
    )
    return {"scenes": assets, "music": item, "effects": fx}
