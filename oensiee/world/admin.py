from django.contrib import admin
from django.contrib.auth import get_user_model

from oensiee.village.models import Village

from .models import ParametersBuilding
from .models import World

User = get_user_model()


class VillageInline(admin.TabularInline):
    model = Village
    extra = 0
    fields = ("name", "x", "y", "owner")
    show_change_link = True


class ParametersBuildingInline(admin.TabularInline):
    model = ParametersBuilding
    extra = 0
    fields = (
        "building_type",
        "max_level",
        "min_level",
        "wood",
        "clay",
        "iron",
        "pop",
        "wood_factor",
        "clay_factor",
        "iron_factor",
        "pop_factor",
        "base_build_time",
        "build_time_factor",
    )
    readonly_fields = ("building_type",)


@admin.register(World)
class WorldAdmin(admin.ModelAdmin):
    list_display = ("id", "name", "width", "height", "speed_multiplier")
    inlines = (VillageInline, ParametersBuildingInline)
    search_fields = ("name",)

    def save_model(self, request, obj, form, change):
        if change:
            obj.save()
        else:
            new_obj = World.objects.create(
                **form.cleaned_data,
            )
            obj.pk = new_obj.pk
            obj.save()
