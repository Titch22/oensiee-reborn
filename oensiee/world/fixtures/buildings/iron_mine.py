from django.utils.translation import gettext_lazy as _

iron_mine = {
    "max_level": 30,
    "min_level": 0,
    "wood": 75,
    "clay": 65,
    "iron": 70,
    "pop": 10,
    "wood_factor": 1.252,
    "clay_factor": 1.275,
    "iron_factor": 1.24,
    "pop_factor": 1.17,
    "base_build_time": "14m24s",
    "build_time_factor": 1.2,
    "requirements": [],
    "building_specific": {
        "base_production": 30,
        "production_factor": 1.16,
    },
    "information": _(
        "Mines iron ore, essential for weapons, armor, and advanced constructions.",
    ),
}
