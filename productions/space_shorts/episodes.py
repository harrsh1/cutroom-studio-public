"""Three original creative treatments. No creator footage or existing sound recording."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SERIES = ROOT / "exports" / "space-shorts"
TEMP = ROOT / ".runtime" / "space-shorts"
MARS = "https://science.nasa.gov/photojournal/sunset-in-mars-gale-crater/"
MOON = "https://science.nasa.gov/moon/moon-phases/"
VENUS = "https://science.nasa.gov/venus/facts/"


def shot(name, top, bottom, *lines):
    return {"name": name, "head": [top, bottom], "lines": list(lines)}


EPISODES = {
    "mars-blue-hour": {
        "title": "Orange or blue?",
        "series": "CHROMA / MARS",
        "format": "Colour prediction → reveal",
        "query": "title:(Mars OR Martian)",
        "url": MARS,
        "quotes": [
            "Dust in the Martian atmosphere has fine particles that permit blue light to penetrate the atmosphere more efficiently than longer-wavelength colors.",
            "compared to the wider scattering of yellow and red colors.",
        ],
        "claims": [
            "The sky near the setting Sun can look blue on Mars.",
            "Dust concentrates blue light nearer the Sun’s direction than the more widely scattered yellow and red.",
        ],
        "concepts": ["red planet", "blue", "dust", "red and yellow"],
        "tags": ["#Mars", "#MarsSunset", "#SpaceScience"],
        "caption": "Where would you look for blue on the red planet? Near the setting Sun. Fine Martian dust changes how colors spread across the sky. Original illustrated reconstruction, not rover footage. AI-generated narration.",
        "cta": "Replay the reveal and compare the halo with the rest of the sky.",
        "experiment": "A color prediction before the reveal may encourage replays; compare average watch time at 24 hours.",
        "notes": [174.61, 220.0, 261.63, 329.63, 261.63],
        "beat": 1.45,
        "scenes": [
            shot(
                "Prediction",
                "Orange",
                "or blue?",
                "Pick a sunset color for the red planet.",
                "Orange, or blue?",
            ),
            shot(
                "Reveal",
                "Look near",
                "the Sun.",
                "On Mars, the sky right around the setting Sun can glow blue.",
            ),
            shot(
                "Mechanism",
                "The secret",
                "is dust.",
                "Fine dust leaves more of the blue light close to the direction of the Sun.",
            ),
            shot(
                "Contrast",
                "One sky.",
                "Two colors.",
                "Red and yellow light spread more widely across the sky.",
            ),
            shot(
                "Loop",
                "Find the",
                "blue halo.",
                "The giveaway isn’t the whole sky.",
                "It’s that little blue halo around the Sun.",
            ),
        ],
    },
    "moon-chair-test": {
        "title": "Does the Moon spin?",
        "series": "ORBIT LAB / LUNA",
        "format": "Follow-the-dot puzzle → try it with a chair",
        "query": "title:(Moon OR Lunar)",
        "url": MOON,
        "quotes": [
            "it spins on its axis exactly once each time it orbits our planet",
            "The Moon is tidally locked with Earth",
        ],
        "claims": [
            "The Moon completes one axial turn per orbit.",
            "Approximately the same hemisphere faces Earth; the diagram simplifies libration.",
        ],
        "concepts": ["moon", "dot", "one turn", "chair"],
        "tags": ["#Moon", "#TidalLocking", "#Astronomy"],
        "caption": "Track the gold dot, not just the Moon’s path. One spin per orbit keeps nearly the same lunar face toward Earth. Try the chair experiment and notice which way your shoulders turn. Original diagrams. AI-generated narration.",
        "cta": "Try walking around a chair while facing its seat.",
        "experiment": "A repeatable physical demonstration may earn saves; compare saves per reach at 24 hours.",
        "notes": [146.83, 220.0, 293.66, 246.94],
        "beat": 0.95,
        "scenes": [
            shot(
                "Mark the face",
                "Does the",
                "Moon spin?",
                "Does the Moon spin?",
                "Keep your eyes on the gold dot.",
            ),
            shot(
                "Half a lap",
                "Follow",
                "the dot.",
                "The dot marks the side facing Earth.",
                "Follow it halfway around the orbit.",
            ),
            shot(
                "A hidden turn",
                "Half a lap.",
                "Half a turn.",
                "The dot still faces Earth, but the Moon has turned halfway around.",
            ),
            shot(
                "Full lap",
                "One orbit.",
                "One turn.",
                "Finish the lap and the Moon has spun once.",
                "One turn for one orbit keeps nearly the same face toward Earth.",
            ),
            shot(
                "Try the test",
                "Try it with",
                "a chair.",
                "Walk around a chair while facing the seat.",
                "You turn too, even though the chair sees your front.",
            ),
        ],
    },
    "venus-clock-race": {
        "title": "A year or a spin?",
        "series": "TIME TRIALS / VENUS",
        "format": "Race between two clocks → photo finish",
        "query": "title:Venus",
        "url": VENUS,
        "quotes": ["243 Earth days long", "one trip around the Sun", "takes only 225 Earth days"],
        "claims": [
            "A Venusian year takes about 225 Earth days.",
            "One full axial spin relative to the stars takes about 243 Earth days, distinct from sunrise-to-sunrise time.",
        ],
        "concepts": ["venus", "orbit", "225", "243", "sunrises"],
        "tags": ["#Venus", "#PlanetaryScience", "#Astronomy"],
        "caption": "On Venus, a birthday beats a full spin. One orbit takes about 225 Earth days; one turn relative to the stars takes about 243. That spin is a different clock from sunrise to sunrise. Original animation. AI-generated narration.",
        "cta": "Call the winner before the clocks stop.",
        "experiment": "A race with a numerical payoff may improve completion; compare comparable 24-hour watch metrics.",
        "notes": [110.0, 164.81, 220.0, 130.81, 196.0],
        "beat": 0.72,
        "scenes": [
            shot(
                "Place a bet",
                "A year",
                "or a spin?",
                "Which ends first on Venus?",
                "A year, or one full spin?",
            ),
            shot(
                "Set the clocks",
                "Start two",
                "clocks.",
                "One clock counts a trip around the Sun.",
                "The other counts a turn relative to the distant stars.",
            ),
            shot(
                "The finish",
                "The year",
                "wins.",
                "After about two hundred twenty five Earth days, Venus has finished its orbit.",
            ),
            shot(
                "The last lap",
                "Still",
                "spinning.",
                "One full spin takes about two hundred forty three Earth days.",
            ),
            shot(
                "The catch",
                "A turn, not",
                "a sunrise.",
                "So on Venus, a birthday comes first.",
                "A spin is not the time between sunrises.",
            ),
        ],
    },
}


def paths(slug):
    out = SERIES / slug
    ev = out / "evidence"
    work = TEMP / slug
    for p in (out, ev, work):
        p.mkdir(parents=True, exist_ok=True)
    return out, ev, work
