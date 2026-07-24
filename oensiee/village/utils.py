from datetime import timedelta

from django.utils import timezone

from oensiee.world.fixtures.units import UNIT_PARAMETERS


def _army_haul_capacity(quantities: dict[str, int]) -> int:
    """Total resources a mixed army can carry — the sum of each unit's haul, not the
    slowest-unit-applies-to-all rule used for speed."""
    return sum(int(UNIT_PARAMETERS[unit_type].haul * quantity) for unit_type, quantity in quantities.items())


def _movement_duration(quantities: dict[str, int], distance: float, world) -> timedelta:
    """Travel time for a mixed army: the *slowest* selected unit's speed (minutes/tile)
    applies to the whole group, scaled by world speed the same way build/training time are
    (BaseBuilding.get_build_time()/get_training_time()) — divided by world.speed_multiplier.
    """
    slowest_speed = max(UNIT_PARAMETERS[unit_type].speed for unit_type in quantities)
    world_speed = world.speed_multiplier or 1
    return timedelta(minutes=slowest_speed * distance) / world_speed


def _create_movement(
    origin,
    destination,
    movement_type: str,
    quantities: dict[str, int],
    world,
    wood: float = 0,
    clay: float = 0,
    iron: float = 0,
):
    """Create a TroopMovement + its TroopMovementUnit rows and schedule its arrival.

    Same two-step filter().update() pattern as start_queued_upgrade()/
    start_queued_recruitment(): set the row first, then attach the resulting Celery
    task id, so a task that fires before this second update still finds the movement.
    """
    from oensiee.village.models import TroopMovement  # lazy to avoid circular import
    from oensiee.village.models import TroopMovementUnit  # lazy to avoid circular import
    from oensiee.village.tasks import resolve_troop_movement  # lazy to avoid circular import

    distance = origin.distance_to(destination)
    arrival_time = timezone.now() + _movement_duration(quantities, distance, world)

    movement = TroopMovement.objects.create(
        origin_village=origin,
        destination_village=destination,
        movement_type=movement_type,
        arrival_time=arrival_time,
        wood=wood,
        clay=clay,
        iron=iron,
    )
    TroopMovementUnit.objects.bulk_create(
        [
            TroopMovementUnit(movement=movement, unit_type=unit_type, quantity=quantity)
            for unit_type, quantity in quantities.items()
        ],
    )

    result = resolve_troop_movement.apply_async(args=[movement.id], eta=arrival_time)
    TroopMovement.objects.filter(id=movement.id).update(celery_task_id=result.id)

    return movement


def resolve_combat(
    attacker_army: dict[str, int],
    defender_army: dict[str, int],
) -> tuple[dict[str, int], dict[str, int]]:
    """Resolve a battle between two armies (unit_type -> count) and return the remaining
    troops for each side, in the same shape.

    Placeholder — real combat math isn't implemented yet, so both armies come out unchanged.
    """
    return dict(attacker_army), dict(defender_army)
