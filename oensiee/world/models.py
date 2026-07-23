import random

from django.db import models


_BARBARIAN_TILE_RATIO = 0.02
_BARBARIAN_MAX_LEVEL = 5


class WorldManager(models.Manager):
    def create(self, *args, **kwargs):
        from oensiee.village.models import ClayPit
        from oensiee.village.models import IronMine
        from oensiee.village.models import TimberCamp
        from oensiee.village.models import Village
        from oensiee.village.models import Warehouse

        obj = super().create(*args, **kwargs)

        num_barbarians = max(1, int(obj.width * obj.height * _BARBARIAN_TILE_RATIO))
        barbarian_villages = []
        for i in range(num_barbarians):
            village = Village.objects.create(
                world=obj,
                name=f"Barbarian {i + 1}",
                owner=None,
            )
            barbarian_villages.append(village)

        village_ids = [v.id for v in barbarian_villages]
        for building_class in (TimberCamp, ClayPit, IronMine, Warehouse):
            buildings = list(building_class.objects.filter(village_id__in=village_ids))
            for b in buildings:
                b.current_level = random.randint(b.current_level, _BARBARIAN_MAX_LEVEL)
            building_class.objects.bulk_update(buildings, ["current_level"])

        return obj


class World(models.Model):
    id = models.AutoField(primary_key=True)
    name = models.CharField(max_length=100)

    speed_multiplier = models.FloatField(default=1)

    width = models.IntegerField()
    height = models.IntegerField()

    objects = WorldManager()

    def __str__(self):
        return self.name

    def player_has_village(self, user):
        return self.villages.filter(owner=user).exists()

    def get_player_count(self):
        return self.villages.filter(owner__isnull=False).values("owner").distinct().count()

    def tick(self):
        for village in self.villages.all():
            village.tick()
