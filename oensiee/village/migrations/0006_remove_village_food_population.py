from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [
        ("village", "0005_building_upgrade_timing"),
    ]

    operations = [
        migrations.RemoveField(
            model_name="village",
            name="food",
        ),
        migrations.RemoveField(
            model_name="village",
            name="population",
        ),
    ]
