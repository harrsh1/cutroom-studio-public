import math
from ..config import settings
from ..schemas import Timeline, TimelineItem
from video_engine.render import render_timeline


def manifest(brief, script, assets):
    c = settings()
    scenes = [
        TimelineItem(
            scene=i,
            frames=math.ceil(pair["voice"]["duration"] * c.fps) + 2,
            narration=scene["narration"],
            transition=scene["transition"],
            **pair,
        )
        for i, (scene, pair) in enumerate(zip(script["scenes"], assets["scenes"]))
    ]
    if len(scenes) != len(script["scenes"]):
        raise ValueError("Missing scene assets")
    return Timeline(
        width=c.width,
        height=c.height,
        fps=c.fps,
        layout=brief["layout"],
        scenes=scenes,
        music=assets["music"],
        effects=assets.get("effects"),
        target_seconds=c.duration,
    )


def edit(timeline, work):
    return render_timeline(timeline, work)
