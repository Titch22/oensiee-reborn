from django.utils.translation import gettext_lazy as _

academy = {
    "max_level": 1,
    "min_level": 0,
    "wood": 15000,
    "clay": 25000,
    "iron": 10000,
    "pop": 80,
    "wood_factor": 2.0,
    "clay_factor": 2.0,
    "iron_factor": 2.0,
    "pop_factor": 1.17,
    "base_build_time": "5d10h24m",
    "build_time_factor": 1.2,
    "requirements": [
        {"building": "headquarters", "level": 20},
        {"building": "smithy", "level": 10},
        {"building": "market", "level": 10},
    ],
    "building_specific": {},
    "information": _("Trains nobles capable of taking control of enemy villages."),
}
