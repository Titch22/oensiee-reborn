from django import template

register = template.Library()


@register.filter
def has_village(world, user):
    """Check if a user has a village in a world."""
    return world.player_has_village(user)


@register.filter
def get_key(d: dict, key: str, default=None):
    """Get a value from a dictionary by key."""
    return d.get(key, default)
