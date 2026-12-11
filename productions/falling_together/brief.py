"""Original, local-only editorial production. No Instagram account or publisher."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "exports" / "falling-together"
EVID = OUT / "evidence"
WORK = ROOT / ".runtime" / "falling-together"
FPS, W, H = 30, 1080, 1920
TITLE = "Why doesn’t this pencil drop?"
NASA = "https://www.nasa.gov/learning-resources/for-kids-and-students/what-is-microgravity-grades-5-8/"
SPACEPLACE = "https://spaceplace.nasa.gov/orbits/en/"
SCENES = [
    {
        "name": "The release",
        "head": ["Why doesn’t this", "pencil drop?"],
        "plate": "01  /  CABIN VIEW",
        "lines": ["Let go of a pencil on the space station.", "Why doesn’t it drop to the floor?"],
    },
    {
        "name": "The measurement",
        "head": ["Gravity is", "still there."],
        "plate": "02  /  GRAVITY CHECK",
        "lines": [
            "It isn’t because gravity is gone.",
            "At the station, Earth’s pull is still about ninety percent as strong as it is at the surface.",
        ],
    },
    {
        "name": "The change of frame",
        "head": ["Watch the floor", "fall, too."],
        "plate": "03  /  EARTH FRAME",
        "lines": [
            "Look from outside the cabin.",
            "The pencil and the station are both falling toward Earth.",
        ],
    },
    {
        "name": "The orbit",
        "head": ["Why it misses", "the ground."],
        "plate": "04  /  ORBIT DIAGRAM",
        "lines": [
            "They’re also moving sideways so fast that the ground curves away as they fall.",
            "That’s an orbit.",
        ],
    },
    {
        "name": "The return",
        "head": ["Same fall.", "No drop."],
        "plate": "05  /  BACK INSIDE",
        "lines": ["Now step back inside.", "The pencil seems to float because the floor is falling with it."],
    },
]
CLAIMS = [
    {
        "statement": "At station altitude, gravity is about 90% of its surface strength.",
        "url": NASA,
        "quote": "Earth’s gravity is about 90 percent of what it is on the planet’s surface.",
    },
    {
        "statement": "The station and unattached objects in it share free fall.",
        "url": NASA,
        "quote": "The spacecraft, its crew and any objects aboard are all falling toward but around Earth.",
    },
    {
        "statement": "Sideways motion and inward gravitational acceleration produce an orbit.",
        "url": SPACEPLACE,
        "quote": "Without gravity, an Earth-orbiting satellite would go off into space along a straight line. With gravity, it is pulled back toward Earth.",
    },
    {
        "statement": "Objects appear to float relative to their falling cabin.",
        "url": NASA,
        "quote": "Since they are all falling together, the crew and objects appear to float when compared with the spacecraft.",
    },
]
CAPTION = (
    "A pencil appears to hover inside the space station. Earth’s gravity still pulls on it; "
    "the cabin is falling with it. Replay the orbit diagram: coral points toward Earth, "
    "and yellow points along the station’s motion.\n\nOriginal animated explanation. AI-generated narration."
)
TAGS = ["#SpaceStation", "#Microgravity", "#Orbit", "#Gravity"]


def directories():
    for path in (OUT, EVID, WORK):
        path.mkdir(parents=True, exist_ok=True)
