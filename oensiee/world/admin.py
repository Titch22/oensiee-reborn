from django.contrib import admin
from django.contrib.auth import get_user_model

from .models import Village
from .models import World

User = get_user_model()


class VillageInline(admin.TabularInline):
    model = Village
    extra = 0
    fields = ("name", "x", "y", "owner")
    show_change_link = True


class UserWorldInline(admin.TabularInline):
    # Inline the M2M "through" table so you can add/remove users from a World in the World admin
    model = User.worlds.through
    extra = 0


@admin.register(World)
class WorldAdmin(admin.ModelAdmin):
    list_display = ("id", "name", "width", "height", "speed_multiplier")
    inlines = (UserWorldInline, VillageInline)
    search_fields = ("name",)


@admin.register(Village)
class VillageAdmin(admin.ModelAdmin):
    list_display = ("id", "name", "world", "x", "y", "owner")
    list_filter = ("world",)
    raw_id_fields = ("owner",)
    search_fields = ("name",)
