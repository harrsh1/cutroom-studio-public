import json
import math
import wave
import numpy as np
from .brief import SCENES, WORK, EVID, FPS, directories
from backend.app.config import settings
from backend.app.integrations.local_media import narrate


def build_audio(
    scenes, work, evidence, subtitles, notes=(130.81, 196.0, 246.94, 164.81, 196.0, 261.63), beat=1.25
):
    c = settings()
    rate = 24000
    blocks = []
    timeline = []
    total = 0
    for idx, scene in enumerate(scenes):
        start = total
        cues = []
        for n, line in enumerate(scene["lines"]):
            voice = work / f"voice-{idx}-{n}.wav"
            narrate(c, line, voice)
            with wave.open(str(voice)) as f:
                assert f.getframerate() == rate and f.getnchannels() == 1
                signal = np.frombuffer(f.readframes(f.getnframes()), "<i2").astype(float) / 32768
            pad = int((0.12 if n == 0 else 0.30) * rate)
            begin = total / rate
            blocks.extend([signal, np.zeros(pad)])
            total += len(signal) + pad
            cues.append({"text": line, "start": round(begin, 4), "end": round((total - pad) / rate, 4)})
        end_frame = math.ceil(total * FPS / rate)
        pad = end_frame * (rate // FPS) - total
        blocks.append(np.zeros(pad))
        total += pad
        timeline.append(
            {
                "index": idx,
                "title": scene["name"],
                "first_frame": start // (rate // FPS),
                "end_frame": end_frame,
                "cues": cues,
            }
        )
    voice = np.concatenate(blocks)
    t = np.arange(len(voice)) / rate
    # Original low, widely spaced synthesizer notes with quiet scene-change accents.
    score = np.zeros_like(t)
    for n, begin in enumerate(np.arange(0, len(t) / rate, beat)):
        f = notes[n % len(notes)]
        pos = int(begin * rate)
        length = min(len(t) - pos, int(1.7 * rate))
        tt = np.arange(length) / rate
        env = (1 - np.exp(-tt * 9)) * np.exp(-tt * 2.8)
        score[pos : pos + length] += (
            0.033 * env * (np.sin(2 * np.pi * f * tt) + 0.2 * np.sin(4 * np.pi * f * tt))
        )
    for scene in timeline[1:]:
        pos = int(scene["first_frame"] / FPS * rate)
        tt = np.arange(min(len(t) - pos, int(0.18 * rate))) / rate
        score[pos : pos + len(tt)] += 0.032 * np.sin(2 * np.pi * (320 * tt + 540 * tt**2)) * np.exp(-tt * 22)
    score *= np.minimum(1, (len(t) / rate - t) * 1.8)

    def write(name, arr):
        with wave.open(str(work / name), "wb") as out:
            out.setparams((1, 2, rate, 0, "NONE", "not compressed"))
            out.writeframes((np.clip(arr, -1, 1) * 32767).astype("<i2").tobytes())

    write("narration.wav", voice)
    write("bed.wav", score)
    (evidence / "timeline.json").write_text(
        json.dumps(timeline, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    def stamp(s):
        ms = round(s * 1000)
        return f"{ms // 3600000:02}:{ms // 60000 % 60:02}:{ms // 1000 % 60:02},{ms % 1000:03}"

    subs = [
        f"{i}\n{stamp(c['start'])} --> {stamp(c['end'])}\n{c['text']}\n"
        for i, c in enumerate([c for sc in timeline for c in sc["cues"]], 1)
    ]
    subtitles.write_text("\n".join(subs), encoding="utf-8")
    print("Kokoro narration, score and timed subtitles:", round(total / rate, 2), "seconds.")


def main():
    from .brief import OUT

    directories()
    build_audio(SCENES, WORK, EVID, OUT / "falling-together.srt")


if __name__ == "__main__":
    main()
