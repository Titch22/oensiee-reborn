from django.contrib import admin
from django.core.exceptions import FieldDoesNotExist

from .models import ClayPit
from .models import Farm
from .models import Headquarters
from .models import IronMine
from .models import TimberCamp
from .models import Village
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

    # common sensible candidate fields for building inlines
    _candidates = (
        "name",
        "building_type",
        "current_level",
        "is_updating",
        "village",
        "owner",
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


@admin.register(Village)
class VillageAdmin(admin.ModelAdmin):
    list_display = pick_available_fields(
        Village,
        ("id", "name", "owner", "population", "created_at"),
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
    ]
    ordering = ("id",)
