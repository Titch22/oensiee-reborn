from django.db import models
from django.utils.timezone import timedelta

from oensiee.world.helpers import map_building_type_to_fixture

from .fixtures.buildings import base_buildings

buildings_type = [(key, base_buildings[key]["building"]) for key in base_buildings]


class WorldManager(models.Manager):
    def create(self, *args, **kwargs):
        obj = super().create(*args, **kwargs)
        print("Creating default building parameters for world", obj.name)
        for building_type in base_buildings:
            ParametersBuilding.objects.get_or_create(
                world=obj,
                building_type=building_type,
                defaults=map_building_type_to_fixture(building_type),
            )
        return obj


class World(models.Model):
    # Keys
    id = models.AutoField(primary_key=True)
    name = models.CharField(max_length=100)

    # Multiplier for everything in this world
    # Could be updated to multiple fields to affect unit fields, resource fields, etc.
    speed_multiplier = models.FloatField(default=1)

    width = models.IntegerField()
    height = models.IntegerField()

    objects = WorldManager()

    def __str__(self):
        return self.name

    def player_has_village(self, user):
        return self.villages.filter(owner=user).exists()

    def get_player_count(self):
        return self.villages.values("owner").distinct().count()

    def tick(self):
        for village in self.villages.all():
            village.tick()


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
    building_specific = models.JSONField(default=dict)

    class Meta:
        unique_together = ("world", "building_type")

    def __str__(self):
        return f"Parameters for {self.building_type} on world {self.world.name}"
