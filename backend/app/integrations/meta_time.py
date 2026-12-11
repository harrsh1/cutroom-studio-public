import re
from datetime import datetime, timezone


def meta_time(value: str) -> datetime:
    """Normalize Graph's compact UTC offset for Python 3.10 as well as newer Python."""
    text = value[:-1] + "+00:00" if value.endswith("Z") else value
    instant = datetime.fromisoformat(re.sub(r"([+-]\d{2})(\d{2})$", r"\1:\2", text))
    if instant.tzinfo is None:
        raise ValueError("Meta timestamp has no UTC offset")
    return instant.astimezone(timezone.utc)
