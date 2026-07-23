import re
from dataclasses import dataclass
from datetime import timedelta

from .academy import academy
from .barracks import barracks
from .church import church
from .clay_pit import clay_pit
from .farm import farm
from .first_church import first_church
from .headquarters import headquarters
from .hiding_place import hiding_place
from .iron_mine import iron_mine
from .market import market
from .rally_point import rally_point
from .smithy import smithy
from .stable import stable
from .statue import statue
from .timber_camp import timber_camp
from .wall import wall
from .warehouse import warehouse
from .watchtower import watchtower
from .workshop import workshop

# ── Build-time string parser ─────────────────────────────────────────────────

_BUILD_TIME_RE = re.compile(r'^(?:(\d+)d)?(?:(\d+)h)?(?:(\d+)m)?(?:(\d+)s)?$')


def parse_build_time(s: str) -> timedelta:
    """Parse '12m', '1h20m', '5d10h24m', '14m24s' → timedelta."""
    m = _BUILD_TIME_RE.match(s)
    if not m or not s:
        raise ValueError(f"Invalid build time format: {s!r}")
    return timedelta(
        days=int(m.group(1) or 0),
        hours=int(m.group(2) or 0),
        minutes=int(m.group(3) or 0),
        seconds=int(m.group(4) or 0),
    )


# ── BuildingParameters dataclass ─────────────────────────────────────────────

@dataclass
class BuildingParameters:
    building_type: str
    max_level: int
    min_level: int
    wood: int
    clay: int
    iron: int
    pop: int
    wood_factor: float
    clay_factor: float
    iron_factor: float
    pop_factor: float
    base_build_time: timedelta
    build_time_factor: float
    requirements: list
    building_specific: dict
    description: str = ""
    information: str = ""


base_buildings = {
    "headquarters": headquarters,
    "barracks": barracks,
    "stable": stable,
    "workshop": workshop,
    "church": church,
    "first_church": first_church,
    "watchtower": watchtower,
    "academy": academy,
    "smithy": smithy,
    "rally_point": rally_point,
    "statue": statue,
    "market": market,
    "timber_camp": timber_camp,
    "clay_pit": clay_pit,
    "iron_mine": iron_mine,
    "farm": farm,
    "warehouse": warehouse,
    "hiding_place": hiding_place,
    "wall": wall,
}


def _make_params(slug: str, b: dict) -> BuildingParameters:
    return BuildingParameters(
        building_type=slug,
        max_level=b["max_level"],
        min_level=b["min_level"],
        wood=b["wood"],
        clay=b["clay"],
        iron=b["iron"],
        pop=b["pop"],
        wood_factor=b["wood_factor"],
        clay_factor=b["clay_factor"],
        iron_factor=b["iron_factor"],
        pop_factor=b["pop_factor"],
        base_build_time=parse_build_time(b["base_build_time"]),
        build_time_factor=b["build_time_factor"],
        requirements=b["requirements"],
        building_specific=b["building_specific"],
        description=b.get("description", ""),
        information=b.get("information", ""),
    )


BUILDING_PARAMETERS: dict[str, BuildingParameters] = {
    slug: _make_params(slug, b) for slug, b in base_buildings.items()
}
