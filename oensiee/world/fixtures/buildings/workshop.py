from django.utils.translation import gettext_lazy as _

workshop = {
    "max_level": 15,
    "min_level": 0,
    "wood": 300,
    "clay": 240,
    "iron": 260,
    "pop": 8,
    "wood_factor": 1.26,
    "clay_factor": 1.28,
    "iron_factor": 1.26,
    "pop_factor": 1.17,
    "base_build_time": "1h20m",
    "build_time_factor": 1.2,
    "requirements": [
        {"building": "headquarters", "level": 10},
        {"building": "smithy", "level": 10},
    ],
    "building_specific": {},
    "information": _("Constructs siege engines such as rams and catapults for sieging enemy walls."),
}
