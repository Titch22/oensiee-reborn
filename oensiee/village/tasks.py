from celery import shared_task
from django.db import models
from django.utils import timezone


_BUILDING_CLASS_MAP: dict | None = None


def _get_building_class(class_name: str):
    """Lazy-built map from class name to concrete building model class."""
    global _BUILDING_CLASS_MAP
    if _BUILDING_CLASS_MAP is None:
        from oensiee.village.models import (
            Barracks,
            ClayPit,
            Farm,
            Headquarters,
            IronMine,
            TimberCamp,
            Warehouse,
        )
        _BUILDING_CLASS_MAP = {
            "Headquarters": Headquarters,
            "TimberCamp": TimberCamp,
            "ClayPit": ClayPit,
            "IronMine": IronMine,
            "Farm": Farm,
            "Warehouse": Warehouse,
            "Barracks": Barracks,
        }
    return _BUILDING_CLASS_MAP.get(class_name)


@shared_task(bind=True, max_retries=3)
def complete_building_upgrade(
    self,
    building_class_name: str,
    building_id: int,
    queue_item_id: int,
) -> None:
    """Finalise a building upgrade: increment level, clear the upgrading flag,
    remove the queue item, and start the next queued upgrade for the village.

    Scheduled with eta= by BaseBuilding.start_queued_upgrade(). The filter on
    is_upgrading=True acts as an idempotency guard so re-delivery is safe.
    """
    building_class = _get_building_class(building_class_name)
    if building_class is None:
        return

    updated = building_class.objects.filter(
        id=building_id,
        is_upgrading=True,
    ).update(
        current_level=models.F("current_level") + 1,
        is_upgrading=False,
        upgrade_finished_time=None,
    )

    if not updated:
        # Row already processed or doesn't exist — nothing to do
        return

    from oensiee.village.models import ConstructionQueueItem  # lazy to avoid circular import

    building = building_class.objects.get(id=building_id)
    ConstructionQueueItem.objects.filter(id=queue_item_id).delete()
    building.village.start_next_queued_upgrade()


@shared_task(bind=True, max_retries=3)
def complete_unit_training(
    self,
    building_class_name: str,
    building_id: int,
    queue_item_id: int,
    expected_completed: int,
) -> None:
    """Complete a single unit within a recruitment batch: increments the village's Troop
    count for that unit type and the item's completed counter. If more units remain in
    the batch, reschedules itself for the next one; otherwise removes the item and
    advances this building's own recruitment queue.

    Scheduled with eta= by BaseRecruitmentBuilding.start_queued_recruitment(). The
    conditional update() on completed=expected_completed is the idempotency guard (mirrors
    the is_upgrading=True->False guard on complete_building_upgrade): a re-delivered or
    duplicate task finds completed already advanced past expected_completed and no-ops.
    """
    from oensiee.village.models import RecruitmentQueueItem, Troop  # lazy to avoid circular import

    building_class = _get_building_class(building_class_name)
    if building_class is None:
        return

    updated = RecruitmentQueueItem.objects.filter(
        id=queue_item_id,
        completed=expected_completed,
    ).update(completed=models.F("completed") + 1)

    if not updated:
        # Already processed (re-delivery) or item no longer exists — nothing to do.
        return

    building = building_class.objects.filter(id=building_id).first()
    if building is None:
        return

    item = RecruitmentQueueItem.objects.filter(id=queue_item_id).first()
    if item is None:
        return

    village = building.village
    Troop.objects.get_or_create(village=village, unit_type=item.unit_type)
    Troop.objects.filter(village=village, unit_type=item.unit_type).update(
        count=models.F("count") + 1,
    )

    if item.completed < item.quantity:
        finish_time = timezone.now() + building.get_training_time(item.unit_type)
        RecruitmentQueueItem.objects.filter(id=item.id).update(next_completion_time=finish_time)
        result = complete_unit_training.apply_async(
            args=[building_class_name, building_id, queue_item_id, item.completed],
            eta=finish_time,
        )
        RecruitmentQueueItem.objects.filter(id=item.id).update(celery_task_id=result.id)
    else:
        queue = item.queue
        RecruitmentQueueItem.objects.filter(id=item.id).delete()
        queue.start_next_queued_item()
