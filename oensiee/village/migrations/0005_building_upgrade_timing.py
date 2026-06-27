from django.db import migrations
from django.db import models


_BUILDING_MODELS = [
    "claypit",
    "farm",
    "headquarters",
    "ironmine",
    "timbercamp",
    "warehouse",
]


class Migration(migrations.Migration):

    dependencies = [
        ("village", "0004_alter_village_clay_alter_village_food_and_more"),
    ]

    operations = [
        # Rename is_updating → is_upgrading on every concrete building table
        *[
            migrations.RenameField(
                model_name=model,
                old_name="is_updating",
                new_name="is_upgrading",
            )
            for model in _BUILDING_MODELS
        ],
        # Add upgrade_finished_time to every concrete building table
        *[
            migrations.AddField(
                model_name=model,
                name="upgrade_finished_time",
                field=models.DateTimeField(blank=True, null=True),
            )
            for model in _BUILDING_MODELS
        ],
    ]
