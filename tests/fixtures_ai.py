"""Explicit model doubles only imported by tests. No network or live publication."""

import wave
import numpy as np
from PIL import Image, ImageDraw
from backend.app.schemas import Creative, Metadata, Review, Screenplay, StyleReading
from backend.app.agents.research import Patterns

LINES = ["Look at the shape of this paper circle.", "Fold the paper and compare the edges."]
CHECK = dict(
    status="PASS",
    evidence="Simulated reviewer response for test fixture frames.",
    timestamp_s=1.0,
    severity="info",
    correction="",
)


class FixtureAI:
    calls = []

    def structured(self, role, instruction, data, schema):
        if schema is Patterns:
            return Patterns(patterns=["Paper folding"], saturation="One fixture source")
        if schema is Creative:
            return Creative(
                topic="Fold a circle",
                approaches=["compare", "fold", "draw"],
                hooks=[LINES[0], "What fits?", "Fold this."],
                hook=LINES[0],
                rationale="Visual comparison",
                storyboard=LINES,
                hypothesis="More saves per reach",
                visual_style="flat geometric shapes",
                layout="editorial",
            )
        if schema is Screenplay:
            return Screenplay(
                scenes=[
                    {
                        "narration": n,
                        "visual": "A geometric illustration of folded paper",
                        "transition": "cut",
                    }
                    for n in LINES
                ],
                claims=[],
                cta=LINES[-1],
            )
        if schema is Metadata:
            return Metadata(
                caption="Compare a paper circle. AI-generated voice.",
                hashtags=["#Paper"],
                keywords=["paper"],
                opening_text=LINES[0],
                cta=LINES[-1],
                pinned_comment=None,
            )
        return Review(**CHECK)

    def embedding(self, text):
        return [1.0] + [0.0] * 1535

    def image(self, prompt, path):
        im = Image.new("RGB", (360, 640), "#214b40")
        ImageDraw.Draw(im).ellipse((30, 130, 330, 430), fill="#f3ad70")
        im.save(path)

    def video(self, prompt, path):
        from video_engine.media import ff

        # Shorter than the narration, deliberately exercising clip looping.
        ff(
            [
                "-f",
                "lavfi",
                "-i",
                "testsrc2=s=360x640:r=24",
                "-t",
                "1",
                "-an",
                "-c:v",
                "libx264",
                "-pix_fmt",
                "yuv420p",
                path,
            ]
        )

    def voice(self, text, path):
        # Audio waveform fixture; not speech. ASR and perceptual QA are test doubles.
        t = np.arange(48000) / 24000
        arr = np.sin(2 * np.pi * 220 * t) * 0.15 * (0.75 + 0.25 * np.sin(t * 5))
        with wave.open(str(path), "wb") as f:
            f.setparams((1, 2, 24000, 0, "NONE", "not compressed"))
            f.writeframes((arr * 32767).astype("<i2").tobytes())

    def transcribe(self, path):
        return {"text": " ".join(LINES), "segments": []}

    def watch(self, role, path, instruction, ctx, schema):
        assert path.is_file() and path.stat().st_size > 1000
        self.calls.append(role)
        if schema is StyleReading:
            return StyleReading(
                hook_duration_s=1,
                **{k: "fixture observation" for k in StyleReading.model_fields if k != "hook_duration_s"},
            )
        return Review(**CHECK)
