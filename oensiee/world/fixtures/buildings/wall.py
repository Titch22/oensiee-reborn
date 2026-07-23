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
    "building_specific": {},
    "information": _("Fortifies your village, boosting its defense against incoming attacks."),
}
