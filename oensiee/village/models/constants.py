from django.utils.translation import gettext_lazy as _

MAX_CONSTRUCTION_QUEUE_SIZE = 5
MAX_RECRUITMENT_QUEUE_SIZE = 5
MAX_UNLOCK_QUEUE_SIZE = 5
TICKS_PER_HOUR = 60

# Which resource field each production building feeds. Shared by
# Village.get_production_rates() and BaseProductionBuilding.tick().
RESOURCE_FIELD_BY_BUILDING_TYPE = {
    "timber_camp": "wood",
    "clay_pit": "clay",
    "iron_mine": "iron",
}

BUILDING_NAMES = {
    "headquarters": _("Headquarters"),
    "timber_camp": _("Timber Camp"),
    "clay_pit": _("Clay Pit"),
    "iron_mine": _("Iron Mine"),
    "farm": _("Farm"),
    "warehouse": _("Warehouse"),
    "barracks": _("Barracks"),
    "stable": _("Stable"),
    "smithy": _("Smithy"),
    "market": _("Market"),
    "rally_point": _("Rally Point"),
    "wall": _("Wall"),
    "hiding_place": _("Hiding Place"),
    "watchtower": _("Watchtower"),
    "academy": _("Academy"),
    "church": _("Church"),
    "first_church": _("First Church"),
    "workshop": _("Workshop"),
    "statue": _("Statue"),
}

UNIT_NAMES = {
    "spear_fighter": _("Spear Fighter"),
    "swordsman": _("Swordsman"),
    "axeman": _("Axeman"),
    "archer": _("Archer"),
    "scout": _("Scout"),
    "light_cavalry": _("Light Cavalry"),
    "mounted_archer": _("Mounted Archer"),
    "heavy_cavalry": _("Heavy Cavalry"),
    "paladin": _("Paladin"),
    "ram": _("Ram"),
    "catapult": _("Catapult"),
    "nobleman": _("Nobleman"),
    "militia": _("Militia"),
}

# Units without an entry here simply render without an icon.
UNIT_IMAGES = {
    "spear_fighter": "images/units/spear.png",
    "swordsman": "images/units/sword.png",
    "axeman": "images/units/axe.png",
    "archer": "images/units/bow.png",
    "scout": "images/units/scout.png",
}

# Which units each recruitment building can train. Extend as Academy gets built.
RECRUITABLE_UNITS = {
    "barracks": ["spear_fighter", "swordsman", "axeman", "archer"],
    "stable": ["scout", "light_cavalry", "mounted_archer", "heavy_cavalry"],
    "workshop": ["ram", "catapult"],
    "statue": ["paladin"]
}

# Buildings the Smithy shows a research section for, in display order. Only buildings the
# village has actually built (current_level > 0) get a section — Stable/Workshop don't
# have model classes yet, so village.get_building_by_type() returns None for them and
# their sections simply never appear until they're implemented.
RESEARCH_BUILDING_TYPES = ["barracks", "stable", "workshop"]

# Per-building-type weight for Village.get_power_points(), reflecting the intended
# hierarchy: Headquarters > Smithy > resource/recruitment buildings > everything else.
# Unlisted building types (e.g. Wall) fall back to the "everything else" weight.
BUILDING_POWER_WEIGHTS = {
    "headquarters": 5,
    "smithy": 4,
    "timber_camp": 2,
    "clay_pit": 2,
    "iron_mine": 2,
    "farm": 2,
    "warehouse": 2,
    "barracks": 2,
    "stable": 2,
    "workshop": 2,
    "academy": 2,
}
BUILDING_POWER_WEIGHT_DEFAULT = 1
