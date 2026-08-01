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
            Smithy,
            Stable,
            TimberCamp,
            Wall,
            Warehouse,
        )
        _BUILDING_CLASS_MAP = {
            "Headquarters": Headquarters,
            "TimberCamp": TimberCamp,
            "ClayPit": ClayPit,
            "IronMine": IronMine,
            "Farm": Farm,
            "Warehouse": Warehouse,
            "Wall": Wall,
            "Barracks": Barracks,
            "Stable": Stable,
            "Smithy": Smithy,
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


@shared_task(bind=True, max_retries=3)
def complete_unit_unlock(self, smithy_id: int, queue_item_id: int) -> None:
    """Finalise a unit unlock: add the unit_type to the village's unlocked_units list,
    remove the queue item, and start the next queued research for this village.

    Scheduled with eta= by Smithy.start_queued_research(). The filter().update() on
    finish_time__isnull=False acts as the idempotency guard (mirrors
    complete_building_upgrade's is_upgrading=True->False guard): a re-delivered task
    finds finish_time already cleared and no-ops.
    """
    from oensiee.village.models import Smithy, UnitUnlockQueueItem, Village  # lazy to avoid circular import

    updated = UnitUnlockQueueItem.objects.filter(
        id=queue_item_id,
        finish_time__isnull=False,
    ).update(finish_time=None)

    if not updated:
        return

    item = UnitUnlockQueueItem.objects.filter(id=queue_item_id).first()
    smithy = Smithy.objects.filter(id=smithy_id).first()
    if item is None or smithy is None:
        return

    village = Village.objects.get(id=smithy.village_id)
    if item.unit_type not in village.unlocked_units:
        village.unlocked_units = [*village.unlocked_units, item.unit_type]
        village.save(update_fields=["unlocked_units"])

    queue = item.queue
    UnitUnlockQueueItem.objects.filter(id=item.id).delete()
    queue.start_next_queued_item()


@shared_task(bind=True, max_retries=3)
def resolve_troop_movement(self, movement_id: int) -> None:
    """Resolve a TroopMovement on arrival: reinforce, come home, or fight.

    Scheduled with eta= by _create_movement() (models.py). The conditional update() on
    resolved=False is the idempotency guard, mirroring complete_building_upgrade's
    is_upgrading=True->False guard: a re-delivered task finds resolved already True and
    no-ops.
    """
    from oensiee.village.models import CombatReport
    from oensiee.village.models import StationedTroop
    from oensiee.village.models import Troop
    from oensiee.village.models import TroopMovement
    from oensiee.village.models import Village
    from oensiee.village.utils import _army_haul_capacity  # lazy to avoid circular import
    from oensiee.village.utils import _create_movement  # lazy to avoid circular import
    from oensiee.village.utils import resolve_combat  # lazy to avoid circular import

    updated = TroopMovement.objects.filter(id=movement_id, resolved=False).update(resolved=True)
    if not updated:
        return

    movement = (
        TroopMovement.objects.select_related("origin_village__world", "destination_village__world")
        .prefetch_related("units")
        .filter(id=movement_id)
        .first()
    )
    if movement is None:
        return

    quantities = {unit.unit_type: unit.quantity for unit in movement.units.all()}

    if movement.movement_type == "support":
        for unit_type, quantity in quantities.items():
            stationed, _created = StationedTroop.objects.get_or_create(
                origin_village=movement.origin_village,
                stationed_at_village=movement.destination_village,
                unit_type=unit_type,
            )
            StationedTroop.objects.filter(id=stationed.id).update(
                count=models.F("count") + quantity,
            )

        if movement.wood or movement.clay or movement.iron:
            Village.objects.filter(id=movement.destination_village_id).update(
                wood=models.F("wood") + movement.wood,
                clay=models.F("clay") + movement.clay,
                iron=models.F("iron") + movement.iron,
            )

        CombatReport.objects.create(
            origin_village=movement.origin_village,
            destination_village=movement.destination_village,
            movement_type="support",
            arrival_time=movement.arrival_time,
            units_sent=quantities,
            wood=movement.wood,
            clay=movement.clay,
            iron=movement.iron,
        )

    elif movement.movement_type == "return":
        for unit_type, quantity in quantities.items():
            troop, _created = Troop.objects.get_or_create(
                village=movement.destination_village,
                unit_type=unit_type,
            )
            Troop.objects.filter(id=troop.id).update(count=models.F("count") + quantity)

        if movement.wood or movement.clay or movement.iron:
            Village.objects.filter(id=movement.destination_village_id).update(
                wood=models.F("wood") + movement.wood,
                clay=models.F("clay") + movement.clay,
                iron=models.F("iron") + movement.iron,
            )

    elif movement.movement_type == "attack":
        defender_village = movement.destination_village
        own_troops = list(defender_village.troops.filter(count__gt=0))
        stationed_troops = list(defender_village.foreign_troops_stationed.filter(count__gt=0))
        defender_army: dict[str, int] = {}
        for troop in own_troops:
            defender_army[troop.unit_type] = defender_army.get(troop.unit_type, 0) + troop.count
        for stationed in stationed_troops:
            defender_army[stationed.unit_type] = defender_army.get(stationed.unit_type, 0) + stationed.count

        wall = defender_village.get_building_by_type("wall")
        defense_multiplier = wall.get_defense_bonus_multiplier() if wall else 1.0

        remaining_attacker, remaining_defender = resolve_combat(
            quantities,
            defender_army,
            defense_multiplier=defense_multiplier,
        )

        # Apply the defender's losses: resolve_combat() only returns an aggregate remaining
        # count per unit type, so the same survive ratio for that type is applied to every
        # source contributing to it — the village's own Troop stock and each StationedTroop
        # reinforcement — which is exact since one ratio applies uniformly per unit type.
        for troop in own_troops:
            ratio = remaining_defender.get(troop.unit_type, 0) / defender_army[troop.unit_type]
            new_count = int(troop.count * ratio)
            if new_count != troop.count:
                Troop.objects.filter(id=troop.id).update(count=new_count)
        for stationed in stationed_troops:
            ratio = remaining_defender.get(stationed.unit_type, 0) / defender_army[stationed.unit_type]
            new_count = int(stationed.count * ratio)
            if new_count != stationed.count:
                StationedTroop.objects.filter(id=stationed.id).update(count=new_count)

        surviving = {unit_type: count for unit_type, count in remaining_attacker.items() if count > 0}

        # A real win: the defense was fully wiped out by combat — covers both "no
        # defenders to begin with" and "defense existed but lost outright". Loot is carried
        # home by whoever survives, so it also requires troops left to carry it.
        won = sum(remaining_defender.values()) == 0
        wood_looted = clay_looted = iron_looted = 0.0
        if won and surviving:
            capacity = _army_haul_capacity(surviving)
            if capacity > 0:
                share = capacity / 3
                available = [defender_village.wood, defender_village.clay, defender_village.iron]
                looted = [min(share, amount) for amount in available]
                leftover = capacity - sum(looted)
                # Hand any capacity a scarce resource couldn't fill to whichever resources
                # still have more available, so a lopsided village doesn't waste haul space.
                for i in range(3):
                    if leftover <= 0:
                        break
                    extra = min(leftover, available[i] - looted[i])
                    looted[i] += extra
                    leftover -= extra
                wood_looted, clay_looted, iron_looted = looted

            if wood_looted or clay_looted or iron_looted:
                Village.objects.filter(id=defender_village.id).update(
                    wood=models.F("wood") - wood_looted,
                    clay=models.F("clay") - clay_looted,
                    iron=models.F("iron") - iron_looted,
                )

        # A surviving scout reports back what it saw — snapshot taken now, after combat,
        # losses and looting have all resolved, so the intel reflects the village's actual
        # post-battle state (e.g. resources net of any looting) rather than how it looked
        # the moment the attack landed.
        spy_intel = None
        if remaining_attacker.get("scout", 0) > 0:
            from oensiee.village.utils import _gather_village_intel  # lazy to avoid circular import

            defender_village.refresh_from_db()
            spy_intel = _gather_village_intel(defender_village)

        CombatReport.objects.create(
            origin_village=movement.origin_village,
            destination_village=movement.destination_village,
            movement_type="attack",
            arrival_time=movement.arrival_time,
            units_sent=quantities,
            remaining_attacker=remaining_attacker,
            remaining_defender=remaining_defender,
            defender_army_before=defender_army,
            defense_multiplier=defense_multiplier,
            wood=wood_looted,
            clay=clay_looted,
            iron=iron_looted,
            spy_intel=spy_intel,
        )

        if surviving:
            _create_movement(
                defender_village,
                movement.origin_village,
                "return",
                surviving,
                defender_village.world,
                wood=wood_looted,
                clay=clay_looted,
                iron=iron_looted,
            )

    movement.delete()
