from ..schemas import Metadata


def metadata(ai, transcript, brief):
    return ai.structured(
        "metadata",
        "Write concise accurate metadata for this finished transcript. Use only directly relevant hashtags. Disclose that the voice is AI-generated in the caption. Keep mentions out.",
        {"transcript": transcript, "brief": brief},
        Metadata,
    )
