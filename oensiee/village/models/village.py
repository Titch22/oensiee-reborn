import math
import random
from typing import TYPE_CHECKING

from django.db import models
from django.utils.translation import gettext_lazy as _

from oensiee.village.utils import _create_movement
from oensiee.world.fixtures.units import UNIT_PARAMETERS

import logging

from .buildings import BUILDING_CLASSES

if TYPE_CHECKING:
    from .buildings import BaseBuilding
from .constants import BUILDING_POWER_WEIGHT_DEFAULT
from .constants import BUILDING_POWER_WEIGHTS
from .constants import RESOURCE_FIELD_BY_BUILDING_TYPE
from .queues import ConstructionQueue
from .queues import RecruitmentQueue
from .queues import UnitUnlockQueue

logger = logging.getLogger(__name__)


class VillageManager(models.Manager):
    def create(self, *args, **kwargs):
        world = kwargs.get("world")
        if world is None:
            msg = "World must be provided to create a Village"
            raise ValueError(msg)
        while True:
            x = random.randint(0, world.width - 1)
            y = random.randint(0, world.height - 1)
            if not Village.objects.filter(
                world=world,
                x=x,
                y=y,
            ).exists():
                break
        created_village = super().create(*args, x=x, y=y, **kwargs)
        for building in BUILDING_CLASSES:
            building.objects.create(village=created_village)

        default_unlocked = [
            unit_type for unit_type, unit in UNIT_PARAMETERS.items() if unit.unlocked_default
        ]
        Village.objects.filter(id=created_village.id).update(unlocked_units=default_unlocked)
        created_village.unlocked_units = default_unlocked

        ConstructionQueue.objects.create(village=created_village)
        RecruitmentQueue.objects.create(village=created_village, building_type="barracks")
        RecruitmentQueue.objects.create(village=created_village, building_type="stable")
        UnitUnlockQueue.objects.create(village=created_village)

        return created_village

    def get_queryset(self):
        return super().get_queryset().select_related("world", "owner")


class Village(models.Model):
    # Keys
    id = models.AutoField(primary_key=True)
    name = models.CharField(max_length=100)
    world = models.ForeignKey(
        "world.World",
        on_delete=models.CASCADE,
        related_name="villages",
    )
    # Coordinates
    x = models.IntegerField(blank=True)
    y = models.IntegerField(blank=True)
    # Resources
    wood = models.FloatField(default=1000, verbose_name=_("wood"))
    iron = models.FloatField(default=1000, verbose_name=_("iron"))
    clay = models.FloatField(default=1000, verbose_name=_("clay"))

    owner = models.ForeignKey(
        "users.User",
        on_delete=models.SET_NULL,
        related_name="villages",
        null=True,
        blank=True,
    )

    unlocked_units = models.JSONField(default=list, blank=True)

    objects = VillageManager()

    class Meta:
        unique_together = ("world", "x", "y")

    def __str__(self):
        return f"{self.name} ({self.x}|{self.y}) in {self.world.name}"

    def tick(self):
        buildings = self.get_buildings()
        for building in buildings.values():
            building.tick()

    def get_buildings(self) -> dict[str, "BaseBuilding"]:
        """Every building for this village, keyed by class name.

        Cached on the instance — buildings are only ever created once, at village
        creation, so this can't go stale within a request (unlike get_population(), which
        reads mutable troop/queue state and is deliberately left uncached).
        """
        if not hasattr(self, "_buildings_cache"):
            buildings = {}
            for building_type in BUILDING_CLASSES:
                building = building_type.objects.get(village=self)
                buildings[building_type.__name__] = building
            self._buildings_cache = buildings
        return self._buildings_cache

    def get_building(self, building_type: str) -> "BaseBuilding | None":
        buildings = self.get_buildings()
        return buildings.get(building_type, None)

    def get_building_by_type(self, building_type: str) -> "BaseBuilding | None":
        """Look up a building by its building_type slug (e.g. 'headquarters')."""
        for building in self.get_buildings().values():
            if building.building_type == building_type:
                return building
        return None

    def get_population(self) -> int:
        """Sum of population upkeep across all buildings and troops, counting what's already
        built/trained *plus* what's currently queued — a building's queued upgrades (via
        get_queued_level()), and a recruitment batch's not-yet-trained units. This matches how
        resources are already reserved immediately when something is queued (do_upgrade()/
        do_recruit() deduct wood/clay/iron upfront) — population needs to be reserved the same
        way, otherwise a player could queue more upgrades/troops than Farm capacity allows.

        Troops always count against the population of the village they were trained in, even
        while away attacking/supporting elsewhere or stationed in another village — they
        haven't been "spent", they're still this village's soldiers, just not physically home.
        """
        total = 0
        for building in self.get_buildings().values():
            planned_level = building.get_queued_level()
            if planned_level > 0:
                params = building.get_parameters()
                total += int(params.pop * (params.pop_factor ** (planned_level - 1)))

        planned_unit_counts: dict[str, int] = {}
        for troop in self.troops.filter(count__gt=0):
            planned_unit_counts[troop.unit_type] = planned_unit_counts.get(troop.unit_type, 0) + troop.count
        for queue in self.recruitment_queues.all():
            for item in queue.items.all():
                remaining = item.quantity - item.completed
                planned_unit_counts[item.unit_type] = planned_unit_counts.get(item.unit_type, 0) + remaining

        # Away attacking/supporting (still counts against this village, not wherever it's
        # headed) — "return" movements are excluded here since their origin_village is
        # wherever the troops are travelling *from* (the battlefield, or the village they
        # were stationed in), not their home; those are picked up below instead.
        for movement in self.outgoing_movements.filter(resolved=False).exclude(movement_type="return").prefetch_related("units"):
            for unit in movement.units.all():
                planned_unit_counts[unit.unit_type] = planned_unit_counts.get(unit.unit_type, 0) + unit.quantity
        # Returning home from an attack or a recalled support — destination_village is home.
        for movement in self.incoming_movements.filter(resolved=False, movement_type="return").prefetch_related("units"):
            for unit in movement.units.all():
                planned_unit_counts[unit.unit_type] = planned_unit_counts.get(unit.unit_type, 0) + unit.quantity
        # Stationed elsewhere as support — still this village's troops.
        for stationed in self.troops_stationed_elsewhere.filter(count__gt=0):
            planned_unit_counts[stationed.unit_type] = planned_unit_counts.get(stationed.unit_type, 0) + stationed.count

        for unit_type, count in planned_unit_counts.items():
            unit = UNIT_PARAMETERS.get(unit_type)
            if unit:
                total += unit.pop * count

        return total

    def get_production_rates(self) -> dict[str, int]:
        """Hourly production rate for wood/clay/iron, from their respective buildings."""
        rates = dict.fromkeys(RESOURCE_FIELD_BY_BUILDING_TYPE.values(), 0)
        for building in self.get_buildings().values():
            field = RESOURCE_FIELD_BY_BUILDING_TYPE.get(building.building_type)
            if field:
                rates[field] = building.get_hourly_production()
        return rates

    def get_unseen_reports_count(self) -> int:
        """Combat reports involving this village (as attacker or defender) that this
        village's owner hasn't opened the detail page for yet."""
        return (
            self.combat_reports_sent.filter(seen_attacker=False).count()
            + self.combat_reports_received.filter(seen_defender=False).count()
        )

    def get_power_points(self) -> int:
        """Rough estimate of this village's overall development, for comparing villages
        at a glance. Each building contributes weight * level**2 — squared so a building's
        contribution compounds with its level rather than growing linearly — where weight
        reflects the building's importance (Headquarters > Smithy > resource/recruitment
        buildings > everything else, per BUILDING_POWER_WEIGHTS). A building at level 0
        (not yet built) contributes nothing."""
        return sum(
            BUILDING_POWER_WEIGHTS.get(building.building_type, BUILDING_POWER_WEIGHT_DEFAULT)
            * building.current_level**2
            for building in self.get_buildings().values()
        )

    def build_table_columns(self):
        return [
            {"label": _("Building"), "key": "building_type"},
            {"label": _("Level"), "key": "current_level"},
            {"label": _("Wood"), "key": "wood"},
            {"label": _("Clay"), "key": "clay"},
            {"label": _("Iron"), "key": "iron"},
            {"label": _("Population"), "key": "pop"},
            {"label": _("Upgrade Time"), "key": "upgrade_time"},
            {"label": _("Actions"), "key": "upgrade_button"},
        ]

    def start_next_queued_upgrade(self) -> None:
        """Start the next pending construction queue item, if none is currently active."""
        if self.queue.items.filter(finish_time__isnull=False).exists():
            return

        next_item = self.queue.items.filter(finish_time__isnull=True).first()
        if next_item is None:
            return

        building = self.get_building_by_type(next_item.building_type)
        if building is None:
            next_item.delete()
            return

        building.start_queued_upgrade(next_item)

    def cancel_queue_item(self, queue_item_id: int) -> tuple[bool, str]:
        """Cancel a queued (or actively building) upgrade, along with any other queued
        upgrades chained *after* it for the same building, fully refunding all of them.
        Upgrades for the same building queued *before* it are left untouched.

        Returns (True, "") on success, or (False, reason_key) on failure.
        """
        item = self.queue.items.filter(id=queue_item_id).first()
        if item is None:
            return False, "not_found"

        building = self.get_building_by_type(item.building_type)
        chained_items = list(
            self.queue.items.filter(building_type=item.building_type, id__gte=item.id),
        )
        active_item = next((i for i in chained_items if i.finish_time is not None), None)

        if building is not None:
            total_refund = {"wood": 0, "clay": 0, "iron": 0}
            for chained_item in chained_items:
                cost = building.get_upgrade_cost(chained_item.target_level)
                for resource in total_refund:
                    total_refund[resource] += cost[resource]

            Village.objects.filter(id=self.id).update(
                wood=models.F("wood") + total_refund["wood"],
                clay=models.F("clay") + total_refund["clay"],
                iron=models.F("iron") + total_refund["iron"],
            )

            if active_item is not None:
                if active_item.celery_task_id:
                    from oensiee.village.tasks import complete_building_upgrade  # lazy to avoid circular import

                    complete_building_upgrade.AsyncResult(active_item.celery_task_id).revoke()

                building.is_upgrading = False
                building.upgrade_finished_time = None
                building.save(update_fields=["is_upgrading", "upgrade_finished_time"])

        for chained_item in chained_items:
            chained_item.delete()

        if active_item is not None:
            self.start_next_queued_upgrade()

        return True, ""

    def distance_to(self, other: "Village") -> float:
        """Straight-line distance in tiles."""
        return math.hypot(self.x - other.x, self.y - other.y)

    def send_troops(
        self,
        destination: "Village",
        movement_type: str,
        quantities: dict[str, int],
        wood: float = 0,
        clay: float = 0,
        iron: float = 0,
    ) -> "TroopMovement":
        """Dispatch `quantities` (unit_type -> count) from this village to `destination`,
        optionally carrying a resource gift (support only — see SendTroopsView).

        Only used for the initial dispatch (attack/support) — the sent units (and any
        resources) are deducted from this village's stock immediately, mirroring how
        do_upgrade()/do_recruit() deduct resources upfront. Return legs (recalled support,
        surviving attackers) don't touch a Troop row or resources at their source since
        those aren't stored anywhere except inside the travelling TroopMovement(Unit) rows
        — see _create_movement().
        """
        for unit_type, quantity in quantities.items():
            Troop.objects.filter(village=self, unit_type=unit_type).update(
                count=models.F("count") - quantity,
            )

        if movement_type != "attack" and (wood or clay or iron):
            Village.objects.filter(id=self.id).update(
                wood=models.F("wood") - wood,
                clay=models.F("clay") - clay,
                iron=models.F("iron") - iron,
            )

        return _create_movement(self, destination, movement_type, quantities, self.world, wood=wood, clay=clay, iron=iron)


class Troop(models.Model):
    """Stock of one unit type currently trained and stationed in a village.

    Not pre-created for every unit type like buildings are — created lazily (get_or_create)
    the first time a batch completes for a given (village, unit_type) pair.
    """

    id = models.AutoField(primary_key=True)
    village = models.ForeignKey(
        Village,
        on_delete=models.CASCADE,
        related_name="troops",
    )
    unit_type = models.CharField(max_length=100)
    count = models.PositiveIntegerField(default=0)

    class Meta:
        unique_together = ("village", "unit_type")

    def __str__(self):
        return f"{self.count}x {self.unit_type} in {self.village.name}"


class TroopMovement(models.Model):
    """A group of troops travelling between two villages, one leg at a time.

    Not a per-village queue like ConstructionQueue/RecruitmentQueue — many movements can be
    in flight for the same village simultaneously, each scheduling its own independent
    Celery completion task (see _create_movement()), so there's no "next in queue" to advance.
    """

    id = models.AutoField(primary_key=True)
    origin_village = models.ForeignKey(
        Village,
        on_delete=models.CASCADE,
        related_name="outgoing_movements",
    )
    destination_village = models.ForeignKey(
        Village,
        on_delete=models.CASCADE,
        related_name="incoming_movements",
    )
    # "attack" | "support" | "return"
    movement_type = models.CharField(max_length=20)
    departed_at = models.DateTimeField(auto_now_add=True)
    arrival_time = models.DateTimeField()
    resolved = models.BooleanField(default=False)
    # Celery AsyncResult id for the scheduled arrival task.
    celery_task_id = models.CharField(max_length=255, null=True, blank=True)
    # Resources this movement is physically carrying: a support's gift to the destination,
    # or loot a "return" leg is bringing home after a winning attack. Zero on an attack's
    # outbound leg and on a recalled support's return — see resolve_troop_movement().
    wood = models.FloatField(default=0)
    clay = models.FloatField(default=0)
    iron = models.FloatField(default=0)

    class Meta:
        ordering = ["arrival_time", "id"]

    def __str__(self):
        return f"{self.movement_type} {self.origin_village_id} -> {self.destination_village_id}"


class TroopMovementUnit(models.Model):
    """One unit-type/quantity line within a TroopMovement's travelling army."""

    id = models.AutoField(primary_key=True)
    movement = models.ForeignKey(
        TroopMovement,
        on_delete=models.CASCADE,
        related_name="units",
    )
    unit_type = models.CharField(max_length=100)
    quantity = models.PositiveIntegerField()

    class Meta:
        unique_together = ("movement", "unit_type")

    def __str__(self):
        return f"{self.quantity}x {self.unit_type}"


class StationedTroop(models.Model):
    """Support troops from origin_village currently reinforcing stationed_at_village.

    Displayed separately from the host village's own Troop stock. Either the origin
    village's owner or the hosting village's owner may recall them (see
    RecallStationedTroopsView), which sends them home as a "return" TroopMovement.
    """

    id = models.AutoField(primary_key=True)
    origin_village = models.ForeignKey(
        Village,
        on_delete=models.CASCADE,
        related_name="troops_stationed_elsewhere",
    )
    stationed_at_village = models.ForeignKey(
        Village,
        on_delete=models.CASCADE,
        related_name="foreign_troops_stationed",
    )
    unit_type = models.CharField(max_length=100)
    count = models.PositiveIntegerField(default=0)

    class Meta:
        unique_together = ("origin_village", "stationed_at_village", "unit_type")

    def __str__(self):
        return f"{self.count}x {self.unit_type} from {self.origin_village.name} at {self.stationed_at_village.name}"


class CombatReport(models.Model):
    """Permanent record of a resolved "attack" or "support" TroopMovement.

    Unlike TroopMovement (deleted once resolved — it only tracks what's in flight),
    reports are never deleted, so both the origin and destination village owners can look
    back at what happened. Created by resolve_troop_movement() just before it deletes the
    TroopMovement it's reporting on. "return" movements don't get a report — there's
    nothing to report on beyond troops simply arriving home.

    units_sent/remaining_attacker/remaining_defender are unit_type -> quantity snapshots
    (JSON, not a child table): unlike TroopMovementUnit, these never need an atomic
    per-unit update after creation, they're a write-once historical record.
    """

    id = models.AutoField(primary_key=True)
    origin_village = models.ForeignKey(
        Village,
        on_delete=models.CASCADE,
        related_name="combat_reports_sent",
    )
    destination_village = models.ForeignKey(
        Village,
        on_delete=models.CASCADE,
        related_name="combat_reports_received",
    )
    # "attack" | "support"
    movement_type = models.CharField(max_length=20)
    arrival_time = models.DateTimeField()
    units_sent = models.JSONField(default=dict)
    # Attack-only — null for "support" reports.
    remaining_attacker = models.JSONField(null=True, blank=True)
    remaining_defender = models.JSONField(null=True, blank=True)
    # The defender's army (own troops + stationed reinforcements) as it stood right before
    # combat — attack-only, null for "support" reports.
    defender_army_before = models.JSONField(null=True, blank=True)
    # The defender's Wall bonus in effect during combat (1.0 = no bonus) — attack-only.
    defense_multiplier = models.FloatField(default=1.0)
    # Resources delivered (support) or looted (attack, 0 if not a win).
    wood = models.FloatField(default=0)
    clay = models.FloatField(default=0)
    iron = models.FloatField(default=0)
    # Whether the origin/destination village's owner has opened this report's detail page.
    seen_attacker = models.BooleanField(default=False)
    seen_defender = models.BooleanField(default=False)
    # Set when at least one scout survived this attack — a snapshot of the defending
    # village's buildings/resources/troops as observed on arrival, attack-only, null
    # unless a scout survived (see resolve_troop_movement()'s "attack" branch).
    spy_intel = models.JSONField(null=True, blank=True)

    class Meta:
        ordering = ["-arrival_time", "-id"]

    def __str__(self):
        return f"{self.movement_type} report: {self.origin_village.name} -> {self.destination_village.name}"
