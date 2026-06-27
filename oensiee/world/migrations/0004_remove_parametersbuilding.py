from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [
        ("world", "0003_parametersbuilding_building_specific"),
    ]

    operations = [
        migrations.DeleteModel(
            name="ParametersBuilding",
        ),
    ]
