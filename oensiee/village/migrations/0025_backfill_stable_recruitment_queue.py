from django.db import migrations


def backfill_stable_recruitment_queue(apps, schema_editor):
    """Give every pre-existing village a RecruitmentQueue for the Stable, same as
    VillageManager.create() now does for a brand-new village — without this, Stable's
    get_recruitment_queue() (village.recruitment_queues.get(building_type="stable"))
    raises DoesNotExist for every village created before the Stable building existed."""
    Village = apps.get_model('village', 'Village')
    RecruitmentQueue = apps.get_model('village', 'RecruitmentQueue')
    for village in Village.objects.all():
        RecruitmentQueue.objects.get_or_create(village=village, building_type='stable')


class Migration(migrations.Migration):

    dependencies = [
        ('village', '0024_combatreport_spy_intel'),
    ]

    operations = [
        migrations.RunPython(backfill_stable_recruitment_queue, migrations.RunPython.noop),
    ]
