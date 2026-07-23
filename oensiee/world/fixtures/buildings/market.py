from django.utils.translation import gettext_lazy as _

market = {
    "max_level": 25,
    "min_level": 0,
    "wood": 100,
    "clay": 100,
    "iron": 100,
    "pop": 20,
    "wood_factor": 1.26,
    "clay_factor": 1.275,
    "iron_factor": 1.26,
    "pop_factor": 1.17,
    "base_build_time": "36m",
    "build_time_factor": 1.2,
    "requirements": [
        {"building": "headquarters", "level": 3},
        {"building": "warehouse", "level": 2},
    ],
    "building_specific": {},
    "information": _("Enables trading resources with other villages via merchants."),
}
