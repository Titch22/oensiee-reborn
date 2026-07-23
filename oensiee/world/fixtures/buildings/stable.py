from django.utils.translation import gettext_lazy as _

stable = {
    "max_level": 20,
    "min_level": 0,
    "wood": 270,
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
        {"building": "barracks", "level": 5},
        {"building": "headquarters", "level": 10},
        {"building": "smithy", "level": 3},
    ],
    "building_specific": {},
    "information": _(
        "Trains cavalry units, faster and more powerful than infantry but costlier to raise.",
    ),
}
