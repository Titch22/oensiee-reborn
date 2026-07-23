from celery import shared_task
from django.db import models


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
