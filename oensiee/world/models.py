from django.db import models
from django.utils.translation import gettext_lazy as _


class World(models.Model):
    # Keys
    id = models.AutoField(primary_key=True)
    name = models.CharField(max_length=100)

    # Multiplier for everything in this world
    # Could be updated to multiple fields to affect unit fields, resource fields, etc.
    speed_multiplier = models.IntegerField(default=1)

    width = models.IntegerField()
    height = models.IntegerField()

    def __str__(self):
        return self.name


class Village(models.Model):
    # Keys
    id = models.AutoField(primary_key=True)
    name = models.CharField(max_length=100)
    world = models.ForeignKey(World, on_delete=models.CASCADE, related_name="villages")
    # Coordinates
    x = models.IntegerField()
    y = models.IntegerField()
    # Resources
    wood = models.IntegerField(default=0, verbose_name=_("wood"))
    iron = models.IntegerField(default=0, verbose_name=_("iron"))
    clay = models.IntegerField(default=0, verbose_name=_("clay"))
    food = models.IntegerField(default=0, verbose_name=_("max_pop"))
    population = models.IntegerField(default=0, verbose_name=_("curr_pop"))

    owner = models.ForeignKey(
        "users.User",
        on_delete=models.SET_NULL,
        related_name="villages",
        null=True,
    )

    def __str__(self):
        return f"{self.name} ({self.x}|{self.y}) in {self.world.name}"
