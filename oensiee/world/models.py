import random

from django.db import models
from django.utils.translation import gettext_lazy as _


class World(models.Model):
    # Keys
    id = models.AutoField(primary_key=True)
    name = models.CharField(max_length=100)

    # Multiplier for everything in this world
    # Could be updated to multiple fields to affect unit fields, resource fields, etc.
    speed_multiplier = models.FloatField(default=1)

    width = models.IntegerField()
    height = models.IntegerField()

    def __str__(self):
        return self.name

    def player_has_village(self, user):
        return self.villages.filter(owner=user).exists()

    def get_player_count(self):
        return self.villages.values("owner").distinct().count()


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

        return super().create(*args, x=x, y=y, **kwargs)


class Village(models.Model):
    objects = VillageManager()
    # Keys
    id = models.AutoField(primary_key=True)
    name = models.CharField(max_length=100)
    world = models.ForeignKey(World, on_delete=models.CASCADE, related_name="villages")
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

    class Meta:
        unique_together = ("world", "x", "y")

    def __str__(self):
        return f"{self.name} ({self.x}|{self.y}) in {self.world.name}"
