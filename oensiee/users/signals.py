from django.db.models.signals import m2m_changed
from django.dispatch import receiver

from oensiee.world.models import Village
from oensiee.world.models import World

from .models import User


@receiver(m2m_changed, sender=User.worlds.through)
def user_worlds_changed(sender, instance, action, reverse, model, pk_set, **kwargs):  # noqa: PLR0913
    """
    Triggered when User.worlds relation changes.

    - action == "pre_remove"  -> before the M2M link(s) are removed
    - action == "post_remove" -> after the M2M link(s) are removed
    pk_set contains the set of World PKs added/removed.
    """
    if action == "post_remove":
        for world_pk in pk_set or []:
            try:
                world = World.objects.get(pk=world_pk)
            except World.DoesNotExist:
                continue

            # Delete all villages in this world owned by the user
            # Delete for now, but maybe turn into barbarian village later
            Village.objects.filter(world=world, owner=instance).delete()
