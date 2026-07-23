from django.utils.translation import gettext_lazy as _

barracks = {
    "max_level": 25,
    "min_level": 0,
    "wood": 200,
    "clay": 170,
    "iron": 90,
    "pop": 7,
    "wood_factor": 1.26,
    "clay_factor": 1.28,
    "iron_factor": 1.26,
    "pop_factor": 1.17,
    "base_build_time": "24m",
    "build_time_factor": 1.2,
    "requirements": [
        {"building": "headquarters", "level": 3},
    ],
    "building_specific": {},
    "information": _("Trains infantry units to defend and expand your village."),
}
