from dataclasses import dataclass
from datetime import timedelta

from oensiee.world.fixtures.time_utils import parse_duration

from .archer import archer
from .axeman import axeman
from .catapult import catapult
from .heavy_cavalry import heavy_cavalry
from .light_cavalry import light_cavalry
from .militia import militia
from .mounted_archer import mounted_archer
from .nobleman import nobleman
from .paladin import paladin
from .ram import ram
from .scout import scout
from .spear_fighter import spear_fighter
from .swordsman import swordsman

# ── UnitParameters dataclass ─────────────────────────────────────────────────


@dataclass
class UnitParameters:
    unit_type: str
    wood: int
    clay: int
    iron: int
    pop: int
    attack: int
    defense: int
    defense_cavalry: int
    defense_archer: int
    speed: float
    haul: int
    base_recruit_time: timedelta
    unlocked_default: bool
    requirements: list
    unlock_wood: int
    unlock_clay: int
    unlock_iron: int
    unlock_time: timedelta


# Barracks: spear_fighter, swordsman, axeman, archer
# Stable: scout, light_cavalry, mounted_archer, heavy_cavalry, paladin
# Workshop: ram, catapult
# Academy: nobleman
# Militia is auto-generated defensively, not recruited from any building.
base_units = {
    "spear_fighter": spear_fighter,
    "swordsman": swordsman,
    "axeman": axeman,
    "archer": archer,
    "scout": scout,
    "light_cavalry": light_cavalry,
    "mounted_archer": mounted_archer,
    "heavy_cavalry": heavy_cavalry,
    "paladin": paladin,
    "ram": ram,
    "catapult": catapult,
    "nobleman": nobleman,
    "militia": militia,
}


def _make_params(slug: str, u: dict) -> UnitParameters:
    return UnitParameters(
        unit_type=slug,
        wood=u["wood"],
        clay=u["clay"],
        iron=u["iron"],
        pop=u["pop"],
        attack=u["attack"],
        defense=u["defense"],
        defense_cavalry=u["defense_cavalry"],
        defense_archer=u["defense_archer"],
        speed=u["speed"],
        haul=u["haul"],
        base_recruit_time=parse_duration(u["base_recruit_time"]),
        unlocked_default=u.get("unlocked_default", False),
        requirements=u.get("requirements", []),
        unlock_wood=u.get("unlock_wood", 0),
        unlock_clay=u.get("unlock_clay", 0),
        unlock_iron=u.get("unlock_iron", 0),
        unlock_time=parse_duration(u.get("unlock_time", "0s")),
    )


UNIT_PARAMETERS: dict[str, UnitParameters] = {
    slug: _make_params(slug, u) for slug, u in base_units.items()
}
