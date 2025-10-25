import random

from django.db import models
from django.urls import reverse
from django.utils.translation import gettext_lazy as _

from oensiee.village.helpers import get_display_link
from oensiee.village.helpers import get_display_text
from oensiee.world.models import ParametersBuilding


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
        existing_buildings = [
            Headquarters,
            TimberCamp,
            ClayPit,
            IronMine,
            Farm,
            Warehouse,
        ]
        for building in existing_buildings:
            building.objects.create(village=created_village)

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
    wood = models.FloatField(default=10, verbose_name=_("wood"))
    iron = models.FloatField(default=10, verbose_name=_("iron"))
    clay = models.FloatField(default=10, verbose_name=_("clay"))
    food = models.FloatField(default=10, verbose_name=_("max_pop"))
    population = models.IntegerField(default=100, verbose_name=_("curr_pop"))

    owner = models.ForeignKey(
        "users.User",
        on_delete=models.SET_NULL,
        related_name="villages",
        null=True,
    )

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
        buildings = {}
        building_types = [
            Headquarters,
            TimberCamp,
            ClayPit,
            IronMine,
            Farm,
            Warehouse,
        ]
        for building_type in building_types:
            building = building_type.objects.get(village=self)
            buildings[building_type.__name__] = building
        return buildings

    def get_building(self, building_type: str) -> "BaseBuilding | None":
        buildings = self.get_buildings()
        return buildings.get(building_type, None)

    def build_table_columns(self):
        return [
            {
                "label": "Building",
                "key": "building_type",
            },
            {
                "label": "Level",
                "key": "current_level",
            },
            {
                "label": "Wood",
                "key": "wood",
            },
            {
                "label": "Clay",
                "key": "clay",
            },
            {
                "label": "Iron",
                "key": "iron",
            },
            {
                "label": "Pop",
                "key": "pop",
            },
            {
                "label": "Upgrade Time",
                "key": "upgrade_time",
            },
            {
                "label": "Actions",
                "key": "upgrade_button",
            },
        ]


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
    is_updating = models.BooleanField(default=False)

    objects = BaseBuildingManager()

    class Meta:
        unique_together = ("village", "building_type")
        abstract = True

    def __str__(self):
        return f"{self.building_type} - lvl {self.current_level} in {self.village.name}"

    def tick(self):
        # Will be implemented in child classes, if needed
        pass

    def get_parameters(self) -> ParametersBuilding:
        return self.village.world.building_parameters.get(
            building_type=self.building_type,
        )

    def get_upgrade_cost(self) -> dict[str, int]:
        params = self.get_parameters()
        next_level = self.current_level + 1
        return {
            "wood": int(params.wood * (params.wood_factor ** (next_level - 1))),
            "clay": int(params.clay * (params.clay_factor ** (next_level - 1))),
            "iron": int(params.iron * (params.iron_factor ** (next_level - 1))),
            "pop": int(params.pop * (params.pop_factor ** (next_level - 1))),
            "time": "IMPLEMENT ME",
        }

    def build_table_row(self) -> dict[str, int]:
        return {
            "building_type": get_display_text(self.building_type),
            "current_level": get_display_text(self.current_level),
            "wood": get_display_text(self.get_upgrade_cost().get("wood", 0)),
            "clay": get_display_text(self.get_upgrade_cost().get("clay", 0)),
            "iron": get_display_text(self.get_upgrade_cost().get("iron", 0)),
            "pop": get_display_text(self.get_upgrade_cost().get("pop", 0)),
            "upgrade_time": get_display_text("TODO"),
            "upgrade_button": get_display_link(
                reverse(
                    "village:upgrade",
                    args=[self.village.world.id, self.village.id, self.building_type],
                ),
                "Upgrade",
            ),
        }


class Headquarters(BaseBuilding):
    building_type = models.CharField(
        max_length=100,
        default="headquarters",
        editable=False,
    )


class BaseProductionBuilding:
    def tick(self):
        params = self.get_parameters()
        base_production = getattr(params, "building_specific", {}).get(
            "base_production",
            0,
        )

        production_factor = getattr(params, "building_specific", {}).get(
            "production_factor",
            0,
        )

        production_amount_per_hour = int(
            base_production + production_factor ** (self.current_level),
        )

        # Could be a global env variable
        ticks_per_hour = 60
        production_amount = round(
            production_amount_per_hour / ticks_per_hour,
            2,
        )  # 1 each minute

        if self.building_type == "timber_camp":
            Village.objects.filter(id=self.village.id).update(
                wood=models.F("wood") + production_amount,
            )
        elif self.building_type == "clay_pit":
            Village.objects.filter(id=self.village.id).update(
                clay=models.F("clay") + production_amount,
            )
        elif self.building_type == "iron_mine":
            Village.objects.filter(id=self.village.id).update(
                iron=models.F("iron") + production_amount,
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


class Warehouse(BaseBuilding):
    building_type = models.CharField(
        max_length=100,
        default="warehouse",
        editable=False,
    )
