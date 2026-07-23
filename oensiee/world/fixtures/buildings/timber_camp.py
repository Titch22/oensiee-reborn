from django.utils.translation import gettext_lazy as _

timber_camp = {
    "max_level": 30,
    "min_level": 0,
    "wood": 50,
    "clay": 60,
    "iron": 40,
    "pop": 5,
    "wood_factor": 1.25,
    "clay_factor": 1.275,
    "iron_factor": 1.245,
    "pop_factor": 1.155,
    "base_build_time": "12m",
    "build_time_factor": 1.2,
    "requirements": [],
    "building_specific": {
        "base_production": 30,
        "production_factor": 1.16,
    },
    "information": _(
        "Harvests wood from the surrounding forests, one of the three core resources "
        "needed for construction and unit training.",
    ),
}
