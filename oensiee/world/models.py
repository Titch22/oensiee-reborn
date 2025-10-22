from django.db import models

# Create your models here.


class World(models.Model):
    id = models.AutoField(primary_key=True)
    name = models.CharField(max_length=100)

    # Multiplier for everything in this world
    # Could be updated to multiple fields, to affect unit fields, resource fields, etc.
    speed_multiplier = models.IntegerField(default=1)

    width = models.IntegerField()
    height = models.IntegerField()

    def __str__(self):
        return self.name


class Village(models.Model):
    id = models.AutoField(primary_key=True)
    name = models.CharField(max_length=100)
    world = models.ForeignKey(World, on_delete=models.CASCADE, related_name="villages")
    x = models.IntegerField()
    y = models.IntegerField()

    owner = models.ForeignKey(
        "users.User",
        on_delete=models.SET_NULL,
        related_name="villages",
        null=True,
    )

    def __str__(self):
        return f"{self.name} ({self.x}|{self.y}) in {self.world.name}"
