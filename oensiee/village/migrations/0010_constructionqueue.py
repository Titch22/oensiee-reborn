import django.db.models.deletion
from django.db import migrations, models


def backfill_construction_queues(apps, schema_editor):
    Village = apps.get_model("village", "Village")
    ConstructionQueue = apps.get_model("village", "ConstructionQueue")
    for village in Village.objects.all():
        ConstructionQueue.objects.get_or_create(village=village)


def backfill_queue_item_queue(apps, schema_editor):
    ConstructionQueueItem = apps.get_model("village", "ConstructionQueueItem")
    for item in ConstructionQueueItem.objects.select_related("village__queue"):
        item.queue = item.village.queue
        item.save(update_fields=["queue"])


class Migration(migrations.Migration):

    dependencies = [
        ("village", "0009_constructionqueueitem_celery_task_id"),
    ]

    operations = [
        migrations.CreateModel(
            name="ConstructionQueue",
            fields=[
                ("id", models.AutoField(primary_key=True, serialize=False)),
                (
                    "village",
                    models.OneToOneField(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="queue",
                        to="village.village",
                    ),
                ),
            ],
        ),
        migrations.RunPython(backfill_construction_queues, migrations.RunPython.noop),
        migrations.AddField(
            model_name="constructionqueueitem",
            name="queue",
            field=models.ForeignKey(
                null=True,
                blank=True,
                on_delete=django.db.models.deletion.CASCADE,
                related_name="items",
                to="village.constructionqueue",
            ),
        ),
        migrations.RunPython(backfill_queue_item_queue, migrations.RunPython.noop),
        migrations.AlterField(
            model_name="constructionqueueitem",
            name="queue",
            field=models.ForeignKey(
                on_delete=django.db.models.deletion.CASCADE,
                related_name="items",
                to="village.constructionqueue",
            ),
        ),
        migrations.RemoveField(
            model_name="constructionqueueitem",
            name="village",
        ),
    ]
