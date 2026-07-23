from django.utils.translation import gettext_lazy as _

farm = {
    "max_level": 30,
    "min_level": 1,
    "wood": 45,
    "clay": 40,
    "iron": 30,
    "pop": 0,
    "wood_factor": 1.3,
    "clay_factor": 1.32,
    "iron_factor": 1.29,
    "pop_factor": 1.0,
    "base_build_time": "16m",
    "build_time_factor": 1.2,
    "requirements": [],
    "building_specific": {
        "base_population": 240,
        "pop_growth_factor": 1.17,
    },
    "information": _(
        "Feeds your population, determining how many troops and workers your village can support.",
    ),
}
