from django.contrib import admin

from .models import Village
from .models import World


@admin.register(World)
class WorldAdmin(admin.ModelAdmin):
    list_display = ("id", "name", "width", "height", "speed_multiplier")
    search_fields = ("name",)


@admin.register(Village)
class VillageAdmin(admin.ModelAdmin):
    list_display = ("id", "name", "world", "x", "y", "owner")
    list_filter = ("world",)
    raw_id_fields = ("owner",)
    search_fields = ("name",)
