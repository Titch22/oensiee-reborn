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


# Which defense stat an attacking unit's power counts against — the classic Tribal Wars
# categorization: infantry/cavalry/archer. Siege (ram/catapult) and the noble/militia
# unarmored units don't have their own category in real TW, so they count as infantry.
UNIT_COMBAT_CATEGORY: dict[str, str] = {
    "spear_fighter": "infantry",
    "swordsman": "infantry",
    "axeman": "infantry",
    "archer": "archer",
    "scout": "cavalry",
    "light_cavalry": "cavalry",
    "mounted_archer": "archer",
    "heavy_cavalry": "cavalry",
    "paladin": "cavalry",
    "ram": "infantry",
    "catapult": "infantry",
    "nobleman": "infantry",
    "militia": "infantry",
}

# Which resolve_combat() implementation to use — see _resolve_combat_classic()/
# _resolve_combat_gradual() below. A plain module constant (same style as
# MAX_CONSTRUCTION_QUEUE_SIZE in models.py) so it's a one-line flip during development,
# rather than a Django setting.
COMBAT_RESOLUTION_METHOD = "classic"  # "classic" | "gradual"


def _effective_defense(attacker_army: dict[str, int], defender_army: dict[str, int]) -> float:
    """Blend the defender's general/cavalry/archer defense totals, weighted by the
    *attacking* army's own infantry/cavalry/archer composition — an all-cavalry attack is
    met by the defender's cavalry defense, a mixed attack by a weighted average.
    """
    category_attack = {"infantry": 0.0, "cavalry": 0.0, "archer": 0.0}
    for unit_type, count in attacker_army.items():
        category = UNIT_COMBAT_CATEGORY.get(unit_type, "infantry")
        category_attack[category] += UNIT_PARAMETERS[unit_type].attack * count

    total_attack = sum(category_attack.values())
    if total_attack == 0:
        return 0.0

    defense_general = sum(UNIT_PARAMETERS[u].defense * c for u, c in defender_army.items())
    defense_cavalry = sum(UNIT_PARAMETERS[u].defense_cavalry * c for u, c in defender_army.items())
    defense_archer = sum(UNIT_PARAMETERS[u].defense_archer * c for u, c in defender_army.items())

    return (
        (category_attack["infantry"] / total_attack) * defense_general
        + (category_attack["cavalry"] / total_attack) * defense_cavalry
        + (category_attack["archer"] / total_attack) * defense_archer
    )


def _apply_ratio(army: dict[str, int], survive_ratio: float) -> dict[str, int]:
    """Apply a survive ratio to each unit count, rounding to the nearest integer.

    Must round rather than truncate: a massively outmatched attacker (e.g. one unit vs.
    thousands) produces a survive_ratio for the winning side that's infinitesimally below
    1.0 — truncating (int()) would floor that down and kill off a "phantom" unit on the
    winning side every time, even though the true fractional loss is nowhere near 0.5 of a
    unit. Rounding lets a genuinely negligible loss come out to exactly 0, matching "an
    overwhelmed attacker just dies without scratching the defense."
    """
    return {unit_type: max(0, round(count * survive_ratio)) for unit_type, count in army.items()}


def _resolve_combat_classic(
    attacker_army: dict[str, int],
    defender_army: dict[str, int],
    total_attack: float,
    effective_defense: float,
) -> tuple[dict[str, int], dict[str, int]]:
    """Real Tribal Wars combat: the losing side is wiped out completely (0 survivors); the
    winning side loses (loser_strength / winner_strength)^1.5 of its own troops — the
    classic TW exponent."""
    if total_attack > effective_defense:
        attacker_survive_ratio = 1 - min(1.0, (effective_defense / total_attack) ** 1.5)
        return _apply_ratio(attacker_army, attacker_survive_ratio), _apply_ratio(defender_army, 0.0)
    if effective_defense > total_attack:
        defender_survive_ratio = 1 - min(1.0, (total_attack / effective_defense) ** 1.5)
        return _apply_ratio(attacker_army, 0.0), _apply_ratio(defender_army, defender_survive_ratio)
    # Exact tie — mutual annihilation.
    return _apply_ratio(attacker_army, 0.0), _apply_ratio(defender_army, 0.0)


def _resolve_combat_gradual(
    attacker_army: dict[str, int],
    defender_army: dict[str, int],
    total_attack: float,
    effective_defense: float,
) -> tuple[dict[str, int], dict[str, int]]:
    """Attrition-style combat: both sides always partially survive, proportional to their
    relative strength — nobody is wiped out in a single battle unless their strength was
    already zero."""
    total_strength = total_attack + effective_defense
    if total_strength == 0:
        return dict(attacker_army), dict(defender_army)
    # Survival scales with a side's *own* strength share — the stronger side keeps more
    # of its troops, the weaker side takes proportionally heavier losses.
    attacker_survive_ratio = total_attack / total_strength
    defender_survive_ratio = effective_defense / total_strength
    return _apply_ratio(attacker_army, attacker_survive_ratio), _apply_ratio(defender_army, defender_survive_ratio)


def resolve_combat(
    attacker_army: dict[str, int],
    defender_army: dict[str, int],
    defense_multiplier: float = 1.0,
) -> tuple[dict[str, int], dict[str, int]]:
    """Resolve a battle between two armies (unit_type -> count) and return the remaining
    troops for each side, in the same shape. Dispatches to the classic or gradual
    resolution method based on COMBAT_RESOLUTION_METHOD.

    `defense_multiplier` folds in static defense bonuses (e.g. the Wall building) that
    apply uniformly regardless of attack type — the caller computes it (it needs the
    defending Village's buildings, which this otherwise-pure army-dict function doesn't
    have access to) and it's applied directly to the blended effective defense.
    """
    total_attack = sum(UNIT_PARAMETERS[u].attack * c for u, c in attacker_army.items())
    effective_defense = _effective_defense(attacker_army, defender_army) * defense_multiplier

    if COMBAT_RESOLUTION_METHOD == "gradual":
        return _resolve_combat_gradual(attacker_army, defender_army, total_attack, effective_defense)
    return _resolve_combat_classic(attacker_army, defender_army, total_attack, effective_defense)
