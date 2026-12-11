from ..schemas import Creative


def strategy(ai, context):
    return ai.structured(
        "strategy",
        "Choose an original, source-grounded concept relevant to the niche. Propose 3 distinct approaches and hooks, select one, storyboard it, and hypothesize a measurable change. Use reference characteristics, never wording or footage. Honor the assigned experimental treatment.",
        context,
        Creative,
    )
