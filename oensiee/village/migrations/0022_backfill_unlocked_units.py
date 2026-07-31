from django.db import migrations


def backfill_unlocked_units(apps, schema_editor):
    """Seed every existing village's unlocked_units with the unit types that are
    unlocked by default, unioned with whatever
    it has already researched — same set VillageManager.create() now seeds for new
    villages, making unlocked_units the single source of truth for lock state."""
    from oensiee.world.fixtures.units import UNIT_PARAMETERS

    default_unlocked = {
        unit_type for unit_type, unit in UNIT_PARAMETERS.items() if unit.unlocked_default
    }

    Village = apps.get_model('village', 'Village')
    for village in Village.objects.all():
        merged = sorted(set(village.unlocked_units) | default_unlocked)
        if merged != village.unlocked_units:
            village.unlocked_units = merged
            village.save(update_fields=['unlocked_units'])


class Migration(migrations.Migration):

    dependencies = [
        ('village', '0021_alter_village_unlocked_units'),
    ]

    operations = [
        migrations.RunPython(backfill_unlocked_units, migrations.RunPython.noop),
    ]
