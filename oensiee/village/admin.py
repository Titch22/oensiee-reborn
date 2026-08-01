from django.contrib import admin
from django.core.exceptions import FieldDoesNotExist

from .models import Barracks
from .models import ClayPit
from .models import CombatReport
from .models import ConstructionQueueItem
from .models import Farm
from .models import Headquarters
from .models import IronMine
from .models import RecruitmentQueueItem
from .models import Stable
from .models import StationedTroop
from .models import TimberCamp
from .models import Troop
from .models import TroopMovement
from .models import TroopMovementUnit
from .models import Village
from .models import Wall
from .models import Warehouse


def pick_available_fields(model, candidates):
    """
    Return a tuple of field names from `candidates` that actually exist on `model`.
    If none are present, return ('pk',) as a safe fallback.
    """
    picked = []
    for name in candidates:
        try:
            model._meta.get_field(name)
            picked.append(name)
        except FieldDoesNotExist:
            continue
    return tuple(picked) or ("pk",)


class BaseBuildingInline(admin.TabularInline):
    extra = 0
    show_change_link = True
    # building_type is editable=False on the model; it must be read-only here too,
    # otherwise Django's ModelForm factory raises FieldError when building the inline form.
    readonly_fields = ("building_type",)

    # common sensible candidate fields for building inlines
    _candidates = (
        "building_type",
        "current_level",
        "is_upgrading",
        "upgrade_finished_time",
        "village",
    )


class HeadquartersInline(BaseBuildingInline):
    model = Headquarters
    fields = pick_available_fields(Headquarters, BaseBuildingInline._candidates)


class TimberCampInline(BaseBuildingInline):
    model = TimberCamp
    fields = pick_available_fields(TimberCamp, BaseBuildingInline._candidates)


class ClayPitInline(BaseBuildingInline):
    model = ClayPit
    fields = pick_available_fields(ClayPit, BaseBuildingInline._candidates)


class IronMineInline(BaseBuildingInline):
    model = IronMine
    fields = pick_available_fields(IronMine, BaseBuildingInline._candidates)


class FarmInline(BaseBuildingInline):
    model = Farm
    fields = pick_available_fields(Farm, BaseBuildingInline._candidates)


class WarehouseInline(BaseBuildingInline):
    model = Warehouse
    fields = pick_available_fields(Warehouse, BaseBuildingInline._candidates)


class WallInline(BaseBuildingInline):
    model = Wall
    fields = pick_available_fields(Wall, BaseBuildingInline._candidates)


class BarracksInline(BaseBuildingInline):
    model = Barracks
    fields = pick_available_fields(Barracks, BaseBuildingInline._candidates)


class StableInline(BaseBuildingInline):
    model = Stable
    fields = pick_available_fields(Stable, BaseBuildingInline._candidates)


@admin.register(Village)
class VillageAdmin(admin.ModelAdmin):
    list_display = pick_available_fields(
        Village,
        ("id", "name", "owner", "created_at"),
    )
    search_fields = list(pick_available_fields(Village, ("name", "owner")))
    list_filter = list(pick_available_fields(Village, ("owner",)))
    inlines = [
        HeadquartersInline,
        TimberCampInline,
        ClayPitInline,
        IronMineInline,
        FarmInline,
        WarehouseInline,
        WallInline,
        BarracksInline,
        StableInline,
    ]
    ordering = ("id",)


@admin.register(ConstructionQueueItem)
class ConstructionQueueItemAdmin(admin.ModelAdmin):
    list_display = pick_available_fields(
        ConstructionQueueItem,
        ("id", "queue", "building_type", "target_level", "queued_at", "finish_time"),
    )
    list_filter = list(pick_available_fields(ConstructionQueueItem, ("queue",)))
    ordering = ("queued_at", "id")


@admin.register(Troop)
class TroopAdmin(admin.ModelAdmin):
    list_display = pick_available_fields(
        Troop,
        ("id", "village", "unit_type", "count"),
    )
    list_filter = list(pick_available_fields(Troop, ("village", "unit_type")))
    ordering = ("village", "unit_type")


@admin.register(RecruitmentQueueItem)
class RecruitmentQueueItemAdmin(admin.ModelAdmin):
    list_display = pick_available_fields(
        RecruitmentQueueItem,
        ("id", "queue", "unit_type", "quantity", "completed", "queued_at", "next_completion_time"),
    )
    list_filter = list(pick_available_fields(RecruitmentQueueItem, ("queue",)))
    ordering = ("queued_at", "id")


class TroopMovementUnitInline(admin.TabularInline):
    model = TroopMovementUnit
    extra = 0


@admin.register(TroopMovement)
class TroopMovementAdmin(admin.ModelAdmin):
    list_display = pick_available_fields(
        TroopMovement,
        ("id", "origin_village", "destination_village", "movement_type", "departed_at", "arrival_time", "resolved"),
    )
    list_filter = list(pick_available_fields(TroopMovement, ("movement_type", "resolved")))
    ordering = ("arrival_time", "id")
    inlines = [TroopMovementUnitInline]


@admin.register(StationedTroop)
class StationedTroopAdmin(admin.ModelAdmin):
    list_display = pick_available_fields(
        StationedTroop,
        ("id", "origin_village", "stationed_at_village", "unit_type", "count"),
    )
    list_filter = list(pick_available_fields(StationedTroop, ("origin_village", "stationed_at_village")))
    ordering = ("stationed_at_village", "unit_type")


@admin.register(CombatReport)
class CombatReportAdmin(admin.ModelAdmin):
    list_display = pick_available_fields(
        CombatReport,
        ("id", "origin_village", "destination_village", "movement_type", "arrival_time"),
    )
    list_filter = list(pick_available_fields(CombatReport, ("movement_type",)))
    ordering = ("-arrival_time", "-id")
