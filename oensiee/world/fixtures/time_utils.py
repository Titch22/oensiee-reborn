import re
from datetime import timedelta

_DURATION_RE = re.compile(r'^(?:(\d+)d)?(?:(\d+)h)?(?:(\d+)m)?(?:(\d+)s)?$')


def parse_duration(s: str) -> timedelta:
    """Parse '12m', '1h20m', '5d10h24m', '14m24s' → timedelta."""
    m = _DURATION_RE.match(s)
    if not m or not s:
        raise ValueError(f"Invalid duration format: {s!r}")
    return timedelta(
        days=int(m.group(1) or 0),
        hours=int(m.group(2) or 0),
        minutes=int(m.group(3) or 0),
        seconds=int(m.group(4) or 0),
    )
