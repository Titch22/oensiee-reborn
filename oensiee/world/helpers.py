import re
from datetime import timedelta

from .fixtures.buildings import base_buildings

_BUILD_TIME_RE = re.compile(r'^(?:(\d+)d)?(?:(\d+)h)?(?:(\d+)m)?(?:(\d+)s)?$')


def parse_build_time(s: str) -> timedelta:
    """Parse a human-readable build time string into a timedelta.

    Accepted format: optional d/h/m/s components, e.g. '12m', '1h20m', '5d10h24m', '14m24s'.
    """
    m = _BUILD_TIME_RE.match(s)
    if not m or not s:
        raise ValueError(f"Invalid build time format: {s!r}")
    return timedelta(
        days=int(m.group(1) or 0),
        hours=int(m.group(2) or 0),
        minutes=int(m.group(3) or 0),
        seconds=int(m.group(4) or 0),
    )


def map_building_type_to_fixture(building_type):
    b = base_buildings[building_type]
    return {
        "max_level": b["max_level"],
        "min_level": b["min_level"],
        "wood": b["wood"],
        "clay": b["clay"],
        "iron": b["iron"],
        "pop": b["pop"],
        "wood_factor": b["wood_factor"],
        "clay_factor": b["clay_factor"],
        "iron_factor": b["iron_factor"],
        "pop_factor": b["pop_factor"],
        "base_build_time": parse_build_time(b["base_build_time"]),
        "build_time_factor": b["build_time_factor"],
        "requirements": b["requirements"],
        "building_specific": b["building_specific"],
    }
