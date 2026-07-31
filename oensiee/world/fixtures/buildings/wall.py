from django.utils.translation import gettext_lazy as _

wall = {
    "max_level": 20,
    "min_level": 0,
    "wood": 50,
    "clay": 100,
    "iron": 20,
    "pop": 5,
    "wood_factor": 1.26,
    "clay_factor": 1.275,
    "iron_factor": 1.26,
    "pop_factor": 1.17,
    "base_build_time": "48m",
    "build_time_factor": 1.2,
    "requirements": [
        {"building": "barracks", "level": 1},
    ],
    # Compounding defense multiplier: 1.05 ** level (+5% at level 1, ~2.65x at level 20).
    "building_specific": {"defense_bonus_factor": 1.05},
    "information": _("Fortifies your village, boosting its defense against incoming attacks."),
}
