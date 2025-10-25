from celery import shared_task

from .models import World


@shared_task
def tick_world(world_id):
    try:
        world = World.objects.get(pk=world_id)
    except World.DoesNotExist:
        return
    world.tick()


@shared_task
def game_loop():
    # enqueue one subtask per world (pass IDs, not model instances)
    for world_id in World.objects.values_list("id", flat=True):
        tick_world.delay(world_id)
