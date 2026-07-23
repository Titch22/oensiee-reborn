from django.utils.translation import gettext_lazy as _

smithy = {
    "max_level": 20,
    "min_level": 0,
    "wood": 220,
    "clay": 180,
    "iron": 240,
    "pop": 20,
    "wood_factor": 1.26,
    "clay_factor": 1.275,
    "iron_factor": 1.26,
    "pop_factor": 1.17,
    "base_build_time": "1h20m",
    "build_time_factor": 1.2,
    "requirements": [
        {"building": "headquarters", "level": 5},
        {"building": "barracks", "level": 1},
    ],
    "building_specific": {},
    "information": _("Researches and forges improved weaponry for your troops."),
}
