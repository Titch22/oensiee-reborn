from django.db import models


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
