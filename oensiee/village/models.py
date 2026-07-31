import math
import random
from datetime import timedelta

from django.db import models
from django.urls import reverse
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from oensiee.village.helpers import format_timedelta
from oensiee.village.helpers import get_display_link
from oensiee.village.helpers import get_display_text
from oensiee.village.utils import _create_movement
from oensiee.world.fixtures.buildings import BUILDING_PARAMETERS
from oensiee.world.fixtures.buildings import BuildingParameters
from oensiee.world.fixtures.units import UNIT_PARAMETERS

import logging

logger = logging.getLogger(__name__)

MAX_CONSTRUCTION_QUEUE_SIZE = 5
MAX_RECRUITMENT_QUEUE_SIZE = 5
MAX_UNLOCK_QUEUE_SIZE = 5
TICKS_PER_HOUR = 60

# Which resource field each production building feeds. Shared by
# Village.get_production_rates() and BaseProductionBuilding.tick().
RESOURCE_FIELD_BY_BUILDING_TYPE = {
    "timber_camp": "wood",
    "clay_pit": "clay",
    "iron_mine": "iron",
}

BUILDING_NAMES = {
    "headquarters": _("Headquarters"),
    "timber_camp": _("Timber Camp"),
    "clay_pit": _("Clay Pit"),
    "iron_mine": _("Iron Mine"),
    "farm": _("Farm"),
    "warehouse": _("Warehouse"),
    "barracks": _("Barracks"),
    "stable": _("Stable"),
    "smithy": _("Smithy"),
    "market": _("Market"),
    "rally_point": _("Rally Point"),
    "wall": _("Wall"),
    "hiding_place": _("Hiding Place"),
    "watchtower": _("Watchtower"),
    "academy": _("Academy"),
    "church": _("Church"),
    "first_church": _("First Church"),
    "workshop": _("Workshop"),
    "statue": _("Statue"),
}

UNIT_NAMES = {
    "spear_fighter": _("Spear Fighter"),
    "swordsman": _("Swordsman"),
    "axeman": _("Axeman"),
    "archer": _("Archer"),
    "scout": _("Scout"),
    "light_cavalry": _("Light Cavalry"),
    "mounted_archer": _("Mounted Archer"),
    "heavy_cavalry": _("Heavy Cavalry"),
    "paladin": _("Paladin"),
    "ram": _("Ram"),
    "catapult": _("Catapult"),
    "nobleman": _("Nobleman"),
    "militia": _("Militia"),
}

# Units without an entry here simply render without an icon.
UNIT_IMAGES = {
    "spear_fighter": "images/units/spear.png",
    "swordsman": "images/units/sword.png",
    "axeman": "images/units/axe.png",
    "archer": "images/units/bow.png",
}

# Which units each recruitment building can train. Extend as Academy gets built.
RECRUITABLE_UNITS = {
    "barracks": ["spear_fighter", "swordsman", "axeman", "archer"],
    "stable": ["scout", "light_cavalry", "mounted_archer", "heavy_cavalry", "paladin"],
    "workshop": ["ram", "catapult"],
}

# Buildings the Smithy shows a research section for, in display order. Only buildings the
# village has actually built (current_level > 0) get a section — Stable/Workshop don't
# have model classes yet, so village.get_building_by_type() returns None for them and
# their sections simply never appear until they're implemented.
RESEARCH_BUILDING_TYPES = ["barracks", "stable", "workshop"]

# Per-building-type weight for Village.get_power_points(), reflecting the intended
# hierarchy: Headquarters > Smithy > resource/recruitment buildings > everything else.
# Unlisted building types (e.g. Wall) fall back to the "everything else" weight.
BUILDING_POWER_WEIGHTS = {
    "headquarters": 5,
    "smithy": 4,
    "timber_camp": 2,
    "clay_pit": 2,
    "iron_mine": 2,
    "farm": 2,
    "warehouse": 2,
    "barracks": 2,
    "stable": 2,
    "workshop": 2,
    "academy": 2,
}
BUILDING_POWER_WEIGHT_DEFAULT = 1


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
            print("zzzzzzzzz")
            Village.objects.filter(id=self.id).update(
                wood=models.F("wood") - wood,
                clay=models.F("clay") - clay,
                iron=models.F("iron") - iron,
            )

        return _create_movement(self, destination, movement_type, quantities, self.world, wood=wood, clay=clay, iron=iron)


class ConstructionQueue(models.Model):
    """Permanent, one-per-village container for that village's ConstructionQueueItem rows.

    Created up front in VillageManager.create(), the same way Headquarters/Warehouse/etc.
    are — a village always has exactly one of these, even with zero queued items.
    """

    id = models.AutoField(primary_key=True)
    village = models.OneToOneField(
        Village,
        on_delete=models.CASCADE,
        related_name="queue",
    )

    def __str__(self):
        return f"Construction queue for {self.village.name}"


class ConstructionQueueItem(models.Model):
    id = models.AutoField(primary_key=True)
    queue = models.ForeignKey(
        ConstructionQueue,
        on_delete=models.CASCADE,
        related_name="items",
    )
    building_type = models.CharField(max_length=100)
    target_level = models.IntegerField()
    queued_at = models.DateTimeField(auto_now_add=True)
    # Set only once this item is actively being built (its turn came up).
    finish_time = models.DateTimeField(null=True, blank=True)
    # Celery AsyncResult id for the scheduled completion task, so it can be
    # revoked if this item is cancelled while active.
    celery_task_id = models.CharField(max_length=255, null=True, blank=True)

    class Meta:
        ordering = ["queued_at", "id"]

    def __str__(self):
        return f"{self.building_type} -> lvl {self.target_level} in {self.queue.village.name}"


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


class RecruitmentQueue(models.Model):
    """Permanent, one-per-(village, building) container for RecruitmentQueueItem rows.

    Unlike ConstructionQueue (one per village), each recruitment building gets its own
    queue, so e.g. Barracks and Stable train troops in parallel, independently of each other.
    """

    id = models.AutoField(primary_key=True)
    village = models.ForeignKey(
        Village,
        on_delete=models.CASCADE,
        related_name="recruitment_queues",
    )
    building_type = models.CharField(max_length=100)

    class Meta:
        unique_together = ("village", "building_type")

    def __str__(self):
        return f"{self.building_type} recruitment queue for {self.village.name}"

    def start_next_queued_item(self) -> None:
        """Start the next pending recruitment batch in this queue, if none is active."""
        if self.items.filter(next_completion_time__isnull=False).exists():
            return

        next_item = self.items.filter(next_completion_time__isnull=True).first()
        if next_item is None:
            return

        building = self.village.get_building_by_type(self.building_type)
        if building is None:
            next_item.delete()
            return

        building.start_queued_recruitment(next_item)


class RecruitmentQueueItem(models.Model):
    """One training order: `quantity` of `unit_type`, completing one unit at a time."""

    id = models.AutoField(primary_key=True)
    queue = models.ForeignKey(
        RecruitmentQueue,
        on_delete=models.CASCADE,
        related_name="items",
    )
    unit_type = models.CharField(max_length=100)
    quantity = models.PositiveIntegerField()
    completed = models.PositiveIntegerField(default=0)
    queued_at = models.DateTimeField(auto_now_add=True)
    # Set only once this item is the active one being trained (its turn came up).
    next_completion_time = models.DateTimeField(null=True, blank=True)
    # Celery AsyncResult id for the scheduled completion of the *current* unit within
    # this batch, so it can be revoked if this item is cancelled while active.
    celery_task_id = models.CharField(max_length=255, null=True, blank=True)

    class Meta:
        ordering = ["queued_at", "id"]

    def __str__(self):
        return f"{self.completed}/{self.quantity} {self.unit_type} in {self.queue.village.name}"


class UnitUnlockQueue(models.Model):
    """One per village — unit-unlock research happens one at a time, FIFO, independent
    of any RecruitmentQueue."""

    id = models.AutoField(primary_key=True)
    village = models.OneToOneField(
        Village,
        on_delete=models.CASCADE,
        related_name="unlock_queue",
    )

    def __str__(self):
        return f"Unit unlock queue for {self.village.name}"

    def start_next_queued_item(self) -> None:
        """Start the next pending unlock research, if none is active."""
        if self.items.filter(finish_time__isnull=False).exists():
            return

        next_item = self.items.filter(finish_time__isnull=True).first()
        if next_item is None:
            return

        smithy = self.village.get_building_by_type("smithy")
        if smithy is None:
            next_item.delete()
            return

        smithy.start_queued_research(next_item)


class UnitUnlockQueueItem(models.Model):
    """One unlock-research order for a single unit_type — no quantity/completed
    counters, unlike RecruitmentQueueItem, since unlocking is a one-time event."""

    id = models.AutoField(primary_key=True)
    queue = models.ForeignKey(
        UnitUnlockQueue,
        on_delete=models.CASCADE,
        related_name="items",
    )
    unit_type = models.CharField(max_length=100)
    queued_at = models.DateTimeField(auto_now_add=True)
    finish_time = models.DateTimeField(null=True, blank=True)
    celery_task_id = models.CharField(max_length=255, null=True, blank=True)

    class Meta:
        ordering = ["queued_at", "id"]

    def __str__(self):
        return f"unlock {self.unit_type} in {self.queue.village.name}"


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

    class Meta:
        ordering = ["-arrival_time", "-id"]

    def __str__(self):
        return f"{self.movement_type} report: {self.origin_village.name} -> {self.destination_village.name}"


class BaseBuildingManager(models.Manager):
    def get_queryset(self):
        return super().get_queryset().select_related("village")

    def create(self, *args, **kwargs):
        obj = super().create(*args, **kwargs)
        parameters = obj.get_parameters()
        obj.current_level = parameters.min_level
        obj.save()
        return obj


class BaseBuilding(models.Model):
    id = models.AutoField(primary_key=True)
    village = models.OneToOneField(
        Village,
        on_delete=models.CASCADE,
    )

    building_type = models.CharField(
        max_length=100,
        editable=False,
    )

    current_level = models.IntegerField(default=0)
    is_upgrading = models.BooleanField(default=False)
    upgrade_finished_time = models.DateTimeField(null=True, blank=True)

    objects = BaseBuildingManager()

    class Meta:
        unique_together = ("village", "building_type")
        abstract = True

    def __str__(self):
        return f"{self.building_type} - lvl {self.current_level} in {self.village.name}"

    def tick(self):
        # Will be implemented in child classes, if needed
        pass

    def get_parameters(self) -> BuildingParameters:
        return BUILDING_PARAMETERS[self.building_type]

    def get_queued_level(self) -> int:
        """Level this building will be at once all of its already-queued upgrades complete."""
        already_queued = self.village.queue.items.filter(building_type=self.building_type).count()
        return self.current_level + already_queued

    def get_upgrade_cost(self, target_level: int | None = None) -> dict[str, int]:
        """Cost to reach `target_level` (defaults to current_level + 1)."""
        params = self.get_parameters()
        next_level = target_level if target_level is not None else self.current_level + 1
        return {
            "wood": int(params.wood * (params.wood_factor ** (next_level - 1))),
            "clay": int(params.clay * (params.clay_factor ** (next_level - 1))),
            "iron": int(params.iron * (params.iron_factor ** (next_level - 1))),
            "pop": int(params.pop * (params.pop_factor ** (next_level - 1))),
        }

    def get_build_time(self, at_level: int | None = None) -> timedelta:
        """Build duration for upgrading from `at_level` (defaults to current_level), scaled by world speed and HQ level."""
        params = self.get_parameters()
        speed = self.village.world.speed_multiplier or 1
        level = self.current_level if at_level is None else at_level
        headquarters_lvl = self.village.get_building_by_type('headquarters').current_level
        # Each HQ level beyond 1 gives a 5% build-time reduction 
        hq_bonus = 1 + 0.05 * (headquarters_lvl - 1)
        raw = params.base_build_time * (params.build_time_factor ** level)
        return raw / (speed * hq_bonus)

    def get_level_table(self) -> list[dict]:
        """Cost/time to reach each level from 1 to max_level, for the building info page."""
        params = self.get_parameters()
        return [
            {
                "level": level,
                "cost": self.get_upgrade_cost(level),
                "build_time": format_timedelta(self.get_build_time(level - 1)),
            }
            for level in range(1, params.max_level + 1)
        ]

    def misc_infos(self) -> list[dict]:
        """Building-specific per-level stat table(s) for the building info page (e.g. production,
        capacity). Overridden per building type; empty by default. Shape is always uniform so the
        template can render any building's misc info with a single generic loop:

            [{"label": <str>, "rows": [{"level": <int>, "value": <str>}, ...]}, ...]
        """
        return []

    def can_upgrade(self) -> tuple[bool, str]:
        """Check whether this building can be upgraded.

        Returns (True, "") on success, or (False, reason_key) on failure.
        Reason keys: max_level | queue_full | not_enough_wood |
                     not_enough_clay | not_enough_iron | not_enough_population |
                     requirement_<type>_<level>

        Multiple upgrades for the same building may be chained: each successive
        call is evaluated against the level the building will be at once its
        already-queued upgrades complete (see get_queued_level()).
        """
        village = self.village
        params = self.get_parameters()

        effective_level = self.get_queued_level()

        if effective_level >= params.max_level:
            return False, "max_level"

        if village.queue.items.count() >= MAX_CONSTRUCTION_QUEUE_SIZE:
            return False, "queue_full"

        cost = self.get_upgrade_cost(effective_level + 1)

        if village.wood < cost["wood"]:
            return False, "not_enough_wood"
        if village.clay < cost["clay"]:
            return False, "not_enough_clay"
        if village.iron < cost["iron"]:
            return False, "not_enough_iron"

        # Population check: next level's upkeep must fit within Farm capacity
        farm = village.get_building_by_type("farm")
        farm_capacity = farm.get_capacity() if farm else 0
        if village.get_population() + cost["pop"] > farm_capacity:
            return False, "not_enough_population"

        # Building requirements (e.g. HQ must be level 3 before Barracks)
        for req in params.requirements:
            req_building = village.get_building_by_type(req["building"])
            if not req_building or req_building.current_level < req["level"]:
                return False, f"requirement_{req['building']}_{req['level']}"

        return True, ""

    def do_upgrade(self) -> None:
        """Deduct resources and enqueue the upgrade in the village's construction queue.

        Caller must verify can_upgrade() first. The upgrade starts immediately if the
        queue is otherwise idle, otherwise it waits its turn (queue is capped at
        MAX_CONSTRUCTION_QUEUE_SIZE and processed one item at a time). If this
        building already has upgrade(s) queued, this one is chained after them.
        """
        target_level = self.get_queued_level() + 1
        cost = self.get_upgrade_cost(target_level)

        Village.objects.filter(id=self.village.id).update(
            wood=models.F("wood") - cost["wood"],
            clay=models.F("clay") - cost["clay"],
            iron=models.F("iron") - cost["iron"],
        )

        ConstructionQueueItem.objects.create(
            queue=self.village.queue,
            building_type=self.building_type,
            target_level=target_level,
        )

        self.village.start_next_queued_upgrade()

    def start_queued_upgrade(self, queue_item: "ConstructionQueueItem") -> None:
        """Actually start ticking down a queued upgrade and schedule its Celery completion.

        Called once the item reaches the head of the construction queue. Uses
        filter().update() rather than queue_item.save() so a concurrent cancel
        (or a nested/eager task run deleting the item) degrades to a no-op
        instead of crashing with "Save with update_fields did not affect any rows".
        """
        from oensiee.village.tasks import complete_building_upgrade  # lazy to avoid circular import

        finish_time = timezone.now() + self.get_build_time()

        self.is_upgrading = True
        self.upgrade_finished_time = finish_time
        self.save(update_fields=["is_upgrading", "upgrade_finished_time"])

        updated = ConstructionQueueItem.objects.filter(id=queue_item.id).update(finish_time=finish_time)
        if not updated:
            # Item was cancelled/removed concurrently — undo the building state and stop.
            self.is_upgrading = False
            self.upgrade_finished_time = None
            self.save(update_fields=["is_upgrading", "upgrade_finished_time"])
            return

        result = complete_building_upgrade.apply_async(
            args=[self.__class__.__name__, self.id, queue_item.id],
            eta=finish_time,
        )
        ConstructionQueueItem.objects.filter(id=queue_item.id).update(celery_task_id=result.id)

    def build_table_row(self, farm_capacity: int = 0, current_population: int = 0) -> dict:
        """Build a row for the buildings table.

        The cost/time/button always reflect the *next* upgrade to queue — i.e. based
        on get_queued_level(), so a building with upgrades already queued can still
        be chained further as long as it's under its max level and the queue has room.
        """
        dash = {"wood": "—", "clay": "—", "iron": "—", "pop": "—"}

        params = self.get_parameters()
        effective_level = self.get_queued_level()
        at_max = effective_level >= params.max_level

        building_type_cell = get_display_link(
            reverse(
                "village:building_detail",
                args=[self.village.world.id, self.village.id, self.building_type],
            ),
            BUILDING_NAMES.get(self.building_type, self.building_type),
        )

        if at_max:
            return {
                "building_type": building_type_cell,
                "current_level": get_display_text(self.current_level),
                **{k: get_display_text(v) for k, v in dash.items()},
                "upgrade_time": get_display_text("—"),
                "upgrade_button": get_display_text(_("Max")),
            }

        cost = self.get_upgrade_cost(effective_level + 1)
        village = self.village

        wood_ok = village.wood >= cost["wood"]
        clay_ok = village.clay >= cost["clay"]
        iron_ok = village.iron >= cost["iron"]
        pop_ok = (current_population + cost["pop"]) <= farm_capacity
        queue_ok = village.queue.items.count() < MAX_CONSTRUCTION_QUEUE_SIZE

        # Building requirements (e.g. HQ must be level 3 before Barracks) — same check as
        # can_upgrade(), so the button doesn't look clickable when the server would reject it.
        unmet_requirements = []
        for req in params.requirements:
            req_building = village.get_building_by_type(req["building"])
            if not req_building or req_building.current_level < req["level"]:
                req_name = BUILDING_NAMES.get(req["building"], req["building"])
                unmet_requirements.append(f"{req_name} {_('level')} {req['level']}")
        requirements_ok = not unmet_requirements

        can = wood_ok and clay_ok and iron_ok and pop_ok and queue_ok and requirements_ok

        if can:
            upgrade_cell = {
                "action": reverse(
                    "village:upgrade",
                    args=[village.world.id, village.id, self.building_type],
                ),
                "label": str(_("Upgrade")),
            }
        else:
            missing = []
            if not wood_ok:
                missing.append(str(_("wood")))
            if not clay_ok:
                missing.append(str(_("clay")))
            if not iron_ok:
                missing.append(str(_("iron")))
            if not pop_ok:
                missing.append(str(_("population")))
            if not queue_ok:
                missing.append(str(_("free queue slot")))
            missing.extend(str(req) for req in unmet_requirements)
            upgrade_cell = {
                "label": str(_("Upgrade")),
                "disabled": True,
                "tooltip": str(_("Missing: ")) + ", ".join(missing),
            }

        def cost_cell(value, ok):
            return {"label": value, "css_class": "" if ok else "cost-insufficient"}

        return {
            "building_type": building_type_cell,
            "current_level": get_display_text(self.current_level),
            "wood": cost_cell(cost["wood"], wood_ok),
            "clay": cost_cell(cost["clay"], clay_ok),
            "iron": cost_cell(cost["iron"], iron_ok),
            "pop": cost_cell(cost["pop"], pop_ok),
            "upgrade_time": get_display_text(format_timedelta(self.get_build_time(effective_level))),
            "upgrade_button": upgrade_cell,
        }


class Headquarters(BaseBuilding):
    building_type = models.CharField(
        max_length=100,
        default="headquarters",
        editable=False,
    )


class BaseProductionBuilding:
    def get_hourly_production(self, at_level: int | None = None) -> int:
        params = self.get_parameters()
        base_production = getattr(params, "building_specific", {}).get(
            "base_production",
            0,
        )

        production_factor = getattr(params, "building_specific", {}).get(
            "production_factor",
            0,
        )

        level = self.current_level if at_level is None else at_level
        return self.village.world.speed_multiplier * int(
            base_production * (production_factor ** level),
        )

    def misc_infos(self) -> list[dict]:
        params = self.get_parameters()
        return [
            {
                "label": _("Production per hour"),
                "rows": [
                    {"level": level, "value": self.get_hourly_production(level)}
                    for level in range(1, params.max_level + 1)
                ],
            },
        ]

    def tick(self):
        production_amount_per_hour = self.get_hourly_production()

        production_amount = round(
            production_amount_per_hour / TICKS_PER_HOUR,
            2,
        )  # 1 each minute

        resource_field = RESOURCE_FIELD_BY_BUILDING_TYPE.get(self.building_type)

        if resource_field is None:
            return

        warehouse = self.village.get_building_by_type("warehouse")
        capacity = warehouse.get_capacity() if warehouse else None

        village = Village.objects.get(id=self.village.id)
        new_value = getattr(village, resource_field) + production_amount
        if capacity is not None:
            new_value = min(new_value, capacity)

        Village.objects.filter(id=self.village.id).update(
            **{resource_field: new_value},
        )


class TimberCamp(BaseProductionBuilding, BaseBuilding):
    building_type = models.CharField(
        max_length=100,
        default="timber_camp",
        editable=False,
    )


class ClayPit(BaseProductionBuilding, BaseBuilding):
    building_type = models.CharField(
        max_length=100,
        default="clay_pit",
        editable=False,
    )


class IronMine(BaseProductionBuilding, BaseBuilding):
    building_type = models.CharField(
        max_length=100,
        default="iron_mine",
        editable=False,
    )


class Farm(BaseBuilding):
    building_type = models.CharField(
        max_length=100,
        default="farm",
        editable=False,
    )

    def get_capacity(self, at_level: int | None = None) -> int:
        """Population capacity at `at_level` (defaults to current_level). Formula: base * factor^(level-1)."""
        params = self.get_parameters()
        base = params.building_specific.get("base_population", 240)
        factor = params.building_specific.get("pop_growth_factor", 1.17)
        level = self.current_level if at_level is None else at_level
        if level <= 0:
            return 0
        return int(base * factor ** (level - 1))

    def misc_infos(self) -> list[dict]:
        params = self.get_parameters()
        return [
            {
                "label": _("Population capacity"),
                "rows": [
                    {"level": level, "value": self.get_capacity(level)}
                    for level in range(1, params.max_level + 1)
                ],
            },
        ]


class Warehouse(BaseBuilding):
    building_type = models.CharField(
        max_length=100,
        default="warehouse",
        editable=False,
    )

    def get_capacity(self, at_level: int | None = None) -> int:
        params = self.get_parameters()
        base = params.building_specific.get("base_capacity", 1000)
        factor = params.building_specific.get("capacity_factor", 1.229)
        level = self.current_level if at_level is None else at_level
        return int(base * factor ** level)

    def misc_infos(self) -> list[dict]:
        params = self.get_parameters()
        return [
            {
                "label": _("Capacity"),
                "rows": [
                    {"level": level, "value": self.get_capacity(level)}
                    for level in range(1, params.max_level + 1)
                ],
            },
        ]


class Wall(BaseBuilding):
    building_type = models.CharField(
        max_length=100,
        default="wall",
        editable=False,
    )

    def get_defense_bonus_multiplier(self, at_level: int | None = None) -> float:
        """Compounding defense multiplier from this wall's level — e.g. factor 1.05 means
        +5% effective defense at level 1, ~2.65x at level 20."""
        params = self.get_parameters()
        factor = params.building_specific.get("defense_bonus_factor", 1.0)
        level = self.current_level if at_level is None else at_level
        return factor ** level

    def misc_infos(self) -> list[dict]:
        params = self.get_parameters()
        return [
            {
                "label": _("Defense bonus"),
                "rows": [
                    {"level": level, "value": f"+{int((self.get_defense_bonus_multiplier(level) - 1) * 100)}%"}
                    for level in range(1, params.max_level + 1)
                ],
            },
        ]


class BaseRecruitmentBuilding:
    """Shared base for recruitment buildings (Barracks, Stable, Workshop)."""

    def get_training_time(self, unit_type: str, at_level: int | None = None) -> timedelta:
        """Duration to train a single unit of `unit_type`, scaled by world speed, this
        building's own level (5%/level above 1), and the village's Headquarters level
        (5%/level above 1, same village-wide discount construction gets from HQ) — so
        recruitment keeps pace with build/production speed as the village develops.
        """
        unit = UNIT_PARAMETERS[unit_type]
        speed = self.village.world.speed_multiplier or 1
        level = self.current_level if at_level is None else at_level
        level_bonus = 1 + 0.05 * (level - 1) if level > 0 else 1
        headquarters_lvl = self.village.get_building_by_type("headquarters").current_level
        hq_bonus = 1 + 0.05 * (headquarters_lvl - 1)
        return unit.base_recruit_time / (speed * level_bonus * hq_bonus)

    def get_recruitment_queue(self) -> "RecruitmentQueue":
        return self.village.recruitment_queues.get(building_type=self.building_type)

    def get_recruitable_units(self) -> list[str]:
        """Unit type slugs this building can train."""
        return RECRUITABLE_UNITS.get(self.building_type, [])

    def get_max_recruitable(self, unit_type: str) -> int:
        """How many of `unit_type` could be queued right now, given the village's current
        wood/clay/iron and remaining population capacity. Assumes this row alone consumes
        the resources — if the player maxes out several rows at once and submits them
        together, later rows may still fail (same simplification as most TW-likes)."""
        if self.current_level <= 0:
            return 0

        unit = UNIT_PARAMETERS.get(unit_type)
        if unit is None:
            return 0

        village = self.village
        limits = []
        if unit.wood > 0:
            limits.append(int(village.wood // unit.wood))
        if unit.clay > 0:
            limits.append(int(village.clay // unit.clay))
        if unit.iron > 0:
            limits.append(int(village.iron // unit.iron))
        if unit.pop > 0:
            farm = village.get_building_by_type("farm")
            farm_capacity = farm.get_capacity() if farm else 0
            remaining_pop = max(0, farm_capacity - village.get_population())
            limits.append(int(remaining_pop // unit.pop))

        return min(limits) if limits else 0

    def can_recruit(self, unit_type: str, quantity: int) -> tuple[bool, str]:
        """Check whether `quantity` of `unit_type` can be queued for training here.

        Returns (True, "") on success, or (False, reason_key) on failure.
        Reason keys: building_not_built | invalid_quantity | unknown_unit | unit_locked |
                     building_level_too_low_<building>_<level> | queue_full |
                     not_enough_wood | not_enough_clay | not_enough_iron | not_enough_population
        """
        if self.current_level <= 0:
            return False, "building_not_built"

        if quantity <= 0:
            return False, "invalid_quantity"

        unit = UNIT_PARAMETERS.get(unit_type)
        if unit is None:
            return False, "unknown_unit"

        village = self.village

        if unit_type not in village.unlocked_units:
            return False, "unit_locked"

        for req in unit.requirements:
            if req["building"] == "smithy":
                continue
            req_building = village.get_building_by_type(req["building"])
            if not req_building or req_building.current_level < req["level"]:
                return False, f"building_level_too_low_{req['building']}_{req['level']}"

        if self.get_recruitment_queue().items.count() >= MAX_RECRUITMENT_QUEUE_SIZE:
            return False, "queue_full"

        wood_cost = int(unit.wood * quantity)
        clay_cost = int(unit.clay * quantity)
        iron_cost = int(unit.iron * quantity)
        pop_cost = int(unit.pop * quantity)

        if village.wood < wood_cost:
            return False, "not_enough_wood"
        if village.clay < clay_cost:
            return False, "not_enough_clay"
        if village.iron < iron_cost:
            return False, "not_enough_iron"

        farm = village.get_building_by_type("farm")
        farm_capacity = farm.get_capacity() if farm else 0
        if village.get_population() + pop_cost > farm_capacity:
            return False, "not_enough_population"

        return True, ""

    def do_recruit(self, unit_type: str, quantity: int) -> None:
        """Deduct resources and enqueue `quantity` of `unit_type` for training here.

        Caller must verify can_recruit() first. Starts immediately if this building's own
        queue is otherwise idle, otherwise waits its turn — processed one unit at a time,
        one queue item per batch order (queue capped at MAX_RECRUITMENT_QUEUE_SIZE).
        """
        unit = UNIT_PARAMETERS[unit_type]

        Village.objects.filter(id=self.village.id).update(
            wood=models.F("wood") - int(unit.wood * quantity),
            clay=models.F("clay") - int(unit.clay * quantity),
            iron=models.F("iron") - int(unit.iron * quantity),
        )

        queue = self.get_recruitment_queue()
        RecruitmentQueueItem.objects.create(
            queue=queue,
            unit_type=unit_type,
            quantity=quantity,
        )

        queue.start_next_queued_item()

    def start_queued_recruitment(self, queue_item: "RecruitmentQueueItem") -> None:
        """Schedule the Celery completion of the *next single unit* in this batch.

        Called once the item reaches the head of this building's recruitment queue, and
        again after each unit in the batch completes, until completed == quantity. Uses
        filter().update() rather than queue_item.save() so a concurrent cancel degrades
        to a no-op instead of crashing.
        """
        from oensiee.village.tasks import complete_unit_training  # lazy to avoid circular import

        finish_time = timezone.now() + self.get_training_time(queue_item.unit_type)

        updated = RecruitmentQueueItem.objects.filter(id=queue_item.id).update(
            next_completion_time=finish_time,
        )
        if not updated:
            return

        result = complete_unit_training.apply_async(
            args=[self.__class__.__name__, self.id, queue_item.id, queue_item.completed],
            eta=finish_time,
        )
        RecruitmentQueueItem.objects.filter(id=queue_item.id).update(celery_task_id=result.id)


class Barracks(BaseRecruitmentBuilding, BaseBuilding):
    building_type = models.CharField(
        max_length=100,
        default="barracks",
        editable=False,
    )


class Smithy(BaseBuilding):
    """Researches unit unlocks — no production, no recruitment queue of its own, just
    its own one-at-a-time UnitUnlockQueue (mirrors ConstructionQueue/RecruitmentQueue
    being separate, independently-shaped queue systems)."""

    building_type = models.CharField(
        max_length=100,
        default="smithy",
        editable=False,
    )

    def get_unlock_time(self, unit_type: str) -> timedelta:
        """No level_bonus/hq_bonus — unlocking is a one-time event, not a repeatable
        production/training action."""
        unit = UNIT_PARAMETERS[unit_type]
        speed = self.village.world.speed_multiplier or 1
        return unit.unlock_time / speed

    def get_unlock_queue(self) -> "UnitUnlockQueue":
        return self.village.unlock_queue

    def get_smithy_requirement(self, unit_type: str) -> int:
        """Minimum Smithy level required before `unit_type` can be queued for research.
        0 if the unit has no smithy requirement entry."""
        unit = UNIT_PARAMETERS[unit_type]
        for req in unit.requirements:
            if req["building"] == "smithy":
                return req["level"]
        return 0

    def is_researching(self, unit_type: str) -> bool:
        return self.get_unlock_queue().items.filter(unit_type=unit_type).exists()

    def can_research(self, unit_type: str) -> tuple[bool, str]:
        """Check whether `unit_type` can be queued for unlock research here.

        Returns (True, "") on success, or (False, reason_key) on failure.
        Reason keys: building_not_built | unknown_unit | already_unlocked |
                     already_researching | queue_full | requirement_smithy_<level> |
                     not_enough_wood | not_enough_clay | not_enough_iron
        """
        if self.current_level <= 0:
            return False, "building_not_built"

        unit = UNIT_PARAMETERS.get(unit_type)
        if unit is None:
            return False, "unknown_unit"

        village = self.village
        if unit_type in village.unlocked_units:
            return False, "already_unlocked"

        if self.is_researching(unit_type):
            return False, "already_researching"

        if self.get_unlock_queue().items.count() >= MAX_UNLOCK_QUEUE_SIZE:
            return False, "queue_full"

        required_level = self.get_smithy_requirement(unit_type)
        if self.current_level < required_level:
            return False, f"requirement_smithy_{required_level}"

        if village.wood < unit.unlock_wood:
            return False, "not_enough_wood"
        if village.clay < unit.unlock_clay:
            return False, "not_enough_clay"
        if village.iron < unit.unlock_iron:
            return False, "not_enough_iron"

        return True, ""

    def do_research(self, unit_type: str) -> None:
        """Deduct resources and enqueue `unit_type` for unlock research.

        Caller must verify can_research() first. Starts immediately if the unlock
        queue is otherwise idle, otherwise waits its turn.
        """
        unit = UNIT_PARAMETERS[unit_type]

        Village.objects.filter(id=self.village.id).update(
            wood=models.F("wood") - unit.unlock_wood,
            clay=models.F("clay") - unit.unlock_clay,
            iron=models.F("iron") - unit.unlock_iron,
        )

        queue = self.get_unlock_queue()
        UnitUnlockQueueItem.objects.create(queue=queue, unit_type=unit_type)

        queue.start_next_queued_item()

    def start_queued_research(self, queue_item: "UnitUnlockQueueItem") -> None:
        """Schedule the Celery completion of this unlock research. Uses filter().update()
        rather than queue_item.save() so a concurrent cancel degrades to a no-op instead
        of crashing, mirroring start_queued_recruitment()."""
        from oensiee.village.tasks import complete_unit_unlock  # lazy to avoid circular import

        finish_time = timezone.now() + self.get_unlock_time(queue_item.unit_type)

        updated = UnitUnlockQueueItem.objects.filter(id=queue_item.id).update(
            finish_time=finish_time,
        )
        if not updated:
            return

        result = complete_unit_unlock.apply_async(
            args=[self.id, queue_item.id],
            eta=finish_time,
        )
        UnitUnlockQueueItem.objects.filter(id=queue_item.id).update(celery_task_id=result.id)

    def get_research_sections(self) -> list[dict]:
        """One entry per built recruitment building (RESEARCH_BUILDING_TYPES), each with
        the unlock state (per village.unlocked_units, the single source of truth for lock
        state) of every unit that building trains, for the Smithy page's research UI.
        Buildings the village hasn't built yet (current_level <= 0, or no model class
        exists for it at all) are simply omitted."""
        village = self.village
        researching_types = set(
            self.get_unlock_queue().items.values_list("unit_type", flat=True),
        )

        sections = []
        for building_type in RESEARCH_BUILDING_TYPES:
            training_building = village.get_building_by_type(building_type)
            if training_building is None or training_building.current_level <= 0:
                continue

            units = []
            for unit_type in RECRUITABLE_UNITS.get(building_type, []):
                required = self.get_smithy_requirement(unit_type)
                units.append(
                    {
                        "unit_type": unit_type,
                        "unlocked": unit_type in village.unlocked_units,
                        "researching": unit_type in researching_types,
                        "smithy_level_required": required,
                        "smithy_level_met": self.current_level >= required,
                    },
                )

            sections.append(
                {
                    "building_type": building_type,
                    "building_name": str(BUILDING_NAMES.get(building_type, building_type)),
                    "units": units,
                },
            )

        return sections


# Every building a village is auto-created with (VillageManager.create()) and the full set
# Village.get_buildings() looks up — one shared list so the two can't drift apart.
BUILDING_CLASSES = [
    Headquarters,
    TimberCamp,
    ClayPit,
    IronMine,
    Farm,
    Warehouse,
    Wall,
    Barracks,
    Smithy,
]
