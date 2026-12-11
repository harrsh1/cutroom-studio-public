from ..schemas import Screenplay, Review


def script(ai, context):
    result = ai.structured(
        "script",
        "Write an original short narration. Open with the selected hook, finish with the CTA. Target 2 spoken words/second. Cite every factual claim with a verbatim supporting quote from a supplied source excerpt.",
        context,
        Screenplay,
    )
    sources = {s["url"]: s["excerpt"] + " " + s["title"] for s in context["research"]["sources"]}
    for claim in result.claims:
        if claim.quote not in sources.get(claim.source_url, ""):
            raise ValueError("Claim citation not found in retrieved evidence")
    check = ai.structured(
        "factcheck",
        "Independently check every spoken factual claim against the supplied excerpts for entailment and coverage. Fail unsupported or misleading claims, even if omitted from the claims list.",
        {"script": result.model_dump(), "sources": sources},
        Review,
    )
    if check.status != "PASS":
        raise ValueError("Factual review requires revision: " + check.correction[:300])
    return result, check
