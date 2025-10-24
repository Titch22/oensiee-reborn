import random
from datetime import timedelta

from django.db import models
from django.utils.translation import gettext_lazy as _

from .fixtures.buildings import base_buildings as BASE_BUILDINGS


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
    wood = models.IntegerField(default=10, verbose_name=_("wood"))
    iron = models.IntegerField(default=10, verbose_name=_("iron"))
    clay = models.IntegerField(default=10, verbose_name=_("clay"))
    food = models.IntegerField(default=10, verbose_name=_("max_pop"))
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


buildings_type = [(b, BASE_BUILDINGS[b]["building"]) for b in BASE_BUILDINGS]


class ParametersBuilding(models.Model):
    id = models.AutoField(primary_key=True)

    world = models.ForeignKey(
        "world.World",
        on_delete=models.CASCADE,
        related_name="building_parameters",
    )
    building_type = models.CharField(
        max_length=100,
        choices=buildings_type,
    )
    max_level = models.IntegerField(default=10)
    min_level = models.IntegerField(default=0)

    # Default prices for upgrades
    wood = models.IntegerField(default=90)
    clay = models.IntegerField(default=80)
    iron = models.IntegerField(default=70)
    pop = models.IntegerField(default=5)

    # Default factors for upgrades

    wood_factor = models.FloatField(default=1.26)
    clay_factor = models.FloatField(default=1.275)
    iron_factor = models.FloatField(default=1.26)
    pop_factor = models.FloatField(default=1.17)

    base_build_time = models.DurationField(default=timedelta(minutes=10))
    build_time_factor = models.FloatField(default=1.2)

    requirements = models.JSONField(default=list)

    class Meta:
        unique_together = ("world", "building_type")

    def __str__(self):
        return f"Parameters for {self.building_type} on world {self.world.name}"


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
        choices=buildings_type,
        editable=False,
    )

    current_level = models.IntegerField(default=0)
    is_updating = models.BooleanField(default=False)

    objects = BaseBuildingManager()

    class Meta:
        unique_together = ("village", "building_type")
        abstract = True

    def __str__(self):
        return f"{self.get_building_type_display()} - lvl {self.current_level} in {
            self.village.name
        }"

    def get_parameters(self) -> ParametersBuilding:
        return ParametersBuilding.objects.get(
            world=self.village.world,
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
        }


class Headquarters(BaseBuilding):
    building_type = models.CharField(
        max_length=100,
        choices=buildings_type,
        default="headquarters",
        editable=False,
    )


class TimberCamp(BaseBuilding):
    building_type = models.CharField(
        max_length=100,
        choices=buildings_type,
        default="timber_camp",
        editable=False,
    )


class ClayPit(BaseBuilding):
    building_type = models.CharField(
        max_length=100,
        choices=buildings_type,
        default="clay_pit",
        editable=False,
    )


class IronMine(BaseBuilding):
    building_type = models.CharField(
        max_length=100,
        choices=buildings_type,
        default="iron_mine",
        editable=False,
    )


class Farm(BaseBuilding):
    building_type = models.CharField(
        max_length=100,
        choices=buildings_type,
        default="farm",
        editable=False,
    )


class Warehouse(BaseBuilding):
    building_type = models.CharField(
        max_length=100,
        choices=buildings_type,
        default="warehouse",
        editable=False,
    )
