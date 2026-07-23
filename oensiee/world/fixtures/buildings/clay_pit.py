from django.utils.translation import gettext_lazy as _

clay_pit = {
    "max_level": 30,
    "min_level": 0,
    "wood": 65,
    "clay": 50,
    "iron": 40,
    "pop": 10,
    "wood_factor": 1.27,
    "clay_factor": 1.265,
    "iron_factor": 1.24,
    "pop_factor": 1.14,
    "base_build_time": "12m",
    "build_time_factor": 1.2,
    "requirements": [],
    "building_specific": {
        "base_production": 30,
        "production_factor": 1.16,
    },
    "information": _(
        "Extracts clay from local deposits, used extensively in buildings and equipment.",
    ),
}
