from django.utils.translation import gettext_lazy as _

warehouse = {
    "max_level": 30,
    "min_level": 1,
    "wood": 60,
    "clay": 50,
    "iron": 40,
    "pop": 0,
    "wood_factor": 1.265,
    "clay_factor": 1.27,
    "iron_factor": 1.245,
    "pop_factor": 1.15,
    "base_build_time": "13m36s",
    "build_time_factor": 1.2,
    "requirements": [],
    "building_specific": {
        "base_capacity": 1000,
        "capacity_factor": 1.229,
    },
    "information": _(
        "Stores your village's resources, protecting a portion of them from being plundered.",
    ),
}
