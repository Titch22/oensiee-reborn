from django.contrib import admin
from django.contrib.auth import get_user_model

from oensiee.village.models import Village

from .models import World

User = get_user_model()


class VillageInline(admin.TabularInline):
    model = Village
    extra = 0
    fields = ("name", "x", "y", "owner")
    show_change_link = True


@admin.register(World)
class WorldAdmin(admin.ModelAdmin):
    list_display = ("id", "name", "width", "height", "speed_multiplier")
    inlines = (VillageInline,)
    search_fields = ("name",)


@admin.register(Village)
class VillageAdmin(admin.ModelAdmin):
    list_display = ("id", "name", "world", "x", "y", "owner")
    list_filter = ("world",)
    raw_id_fields = ("owner",)
    search_fields = ("name",)
