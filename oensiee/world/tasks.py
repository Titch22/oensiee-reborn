import logging

from celery import shared_task
from django.db import models as db_models
from django.utils import timezone

from .models import World

logger = logging.getLogger(__name__)

_BUILDING_CLASSES = None


def _get_building_classes():
    """Lazy import to avoid circular dependencies at module load time."""
    global _BUILDING_CLASSES
    if _BUILDING_CLASSES is None:
        from oensiee.village.models import (
            ClayPit,
            Farm,
            Headquarters,
            IronMine,
            TimberCamp,
            Warehouse,
        )
        _BUILDING_CLASSES = (Headquarters, TimberCamp, ClayPit, IronMine, Farm, Warehouse)
    return _BUILDING_CLASSES


@shared_task
def tick_world(world_id: int) -> None:
    """Tick a single world (can be dispatched standalone, e.g. for testing)."""
    try:
        world = World.objects.get(pk=world_id)
    except World.DoesNotExist:
        return
    world.tick()


@shared_task
def game_tick() -> None:
    """Main game loop, fired every tick by Celery Beat.

    1. Resource production — call tick() on every building in every village
       so that timber camps, clay pits and iron mines credit their output.

    """
    building_classes = _get_building_classes()

    # ── 1. Resource production ──────────────────────────────────────────────
    world_ids = list(World.objects.values_list("id", flat=True))
    for world_id in world_ids:
        tick_world(world_id)
    logger.debug("game_tick: triggered tick for %d world(s)", len(world_ids))
