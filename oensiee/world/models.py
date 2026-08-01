import random

from django.db import models


_BARBARIAN_TILE_RATIO = 0.02
_BARBARIAN_MAX_LEVEL = 5


class World(models.Model):
    id = models.AutoField(primary_key=True)
    name = models.CharField(max_length=100)

    speed_multiplier = models.FloatField(default=1)

    width = models.IntegerField()
    height = models.IntegerField()

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        """Populate barbarian villages right after a world is first created.

        Lives here (not a custom Manager.create() override) so it fires regardless of
        how the World gets created — direct `World.objects.create(...)` calls, but also
        the Django admin "Add World" form, which builds the instance via ModelForm and
        calls `instance.save()` directly, never touching the manager's create().
        """
        is_new = self.pk is None
        super().save(*args, **kwargs)
        if is_new:
            self._create_barbarian_villages()

    def _create_barbarian_villages(self) -> None:
        from oensiee.village.models import ClayPit
        from oensiee.village.models import IronMine
        from oensiee.village.models import TimberCamp
        from oensiee.village.models import Village
        from oensiee.village.models import Warehouse

        num_barbarians = max(1, int(self.width * self.height * _BARBARIAN_TILE_RATIO))
        barbarian_villages = []
        for i in range(num_barbarians):
            village = Village.objects.create(
                world=self,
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

    def player_has_village(self, user):
        return self.villages.filter(owner=user).exists()

    def get_player_count(self):
        return self.villages.filter(owner__isnull=False).values("owner").distinct().count()

    def tick(self):
        for village in self.villages.all():
            village.tick()
