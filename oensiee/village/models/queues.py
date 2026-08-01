from django.db import models

# FKs below reference "village.Village" by string (rather than importing the Village
# class from .village) to avoid a circular import: village.py imports these queue
# classes for VillageManager.create()/BaseBuilding/BaseRecruitmentBuilding/Smithy, so
# this module must not import back from village.py.


class ConstructionQueue(models.Model):
    """Permanent, one-per-village container for that village's ConstructionQueueItem rows.

    Created up front in VillageManager.create(), the same way Headquarters/Warehouse/etc.
    are — a village always has exactly one of these, even with zero queued items.
    """

    id = models.AutoField(primary_key=True)
    village = models.OneToOneField(
        "village.Village",
        on_delete=models.CASCADE,
        related_name="queue",
    )

    def __str__(self):
        return f"Construction queue for {self.village.name}"


class ConstructionQueueItem(models.Model):
    id = models.AutoField(primary_key=True)
    queue = models.ForeignKey(
        ConstructionQueue,
        on_delete=models.CASCADE,
        related_name="items",
    )
    building_type = models.CharField(max_length=100)
    target_level = models.IntegerField()
    queued_at = models.DateTimeField(auto_now_add=True)
    # Set only once this item is actively being built (its turn came up).
    finish_time = models.DateTimeField(null=True, blank=True)
    # Celery AsyncResult id for the scheduled completion task, so it can be
    # revoked if this item is cancelled while active.
    celery_task_id = models.CharField(max_length=255, null=True, blank=True)

    class Meta:
        ordering = ["queued_at", "id"]

    def __str__(self):
        return f"{self.building_type} -> lvl {self.target_level} in {self.queue.village.name}"


class RecruitmentQueue(models.Model):
    """Permanent, one-per-(village, building) container for RecruitmentQueueItem rows.

    Unlike ConstructionQueue (one per village), each recruitment building gets its own
    queue, so e.g. Barracks and Stable train troops in parallel, independently of each other.
    """

    id = models.AutoField(primary_key=True)
    village = models.ForeignKey(
        "village.Village",
        on_delete=models.CASCADE,
        related_name="recruitment_queues",
    )
    building_type = models.CharField(max_length=100)

    class Meta:
        unique_together = ("village", "building_type")

    def __str__(self):
        return f"{self.building_type} recruitment queue for {self.village.name}"

    def start_next_queued_item(self) -> None:
        """Start the next pending recruitment batch in this queue, if none is active."""
        if self.items.filter(next_completion_time__isnull=False).exists():
            return

        next_item = self.items.filter(next_completion_time__isnull=True).first()
        if next_item is None:
            return

        building = self.village.get_building_by_type(self.building_type)
        if building is None:
            next_item.delete()
            return

        building.start_queued_recruitment(next_item)


class RecruitmentQueueItem(models.Model):
    """One training order: `quantity` of `unit_type`, completing one unit at a time."""

    id = models.AutoField(primary_key=True)
    queue = models.ForeignKey(
        RecruitmentQueue,
        on_delete=models.CASCADE,
        related_name="items",
    )
    unit_type = models.CharField(max_length=100)
    quantity = models.PositiveIntegerField()
    completed = models.PositiveIntegerField(default=0)
    queued_at = models.DateTimeField(auto_now_add=True)
    # Set only once this item is the active one being trained (its turn came up).
    next_completion_time = models.DateTimeField(null=True, blank=True)
    # Celery AsyncResult id for the scheduled completion of the *current* unit within
    # this batch, so it can be revoked if this item is cancelled while active.
    celery_task_id = models.CharField(max_length=255, null=True, blank=True)

    class Meta:
        ordering = ["queued_at", "id"]

    def __str__(self):
        return f"{self.completed}/{self.quantity} {self.unit_type} in {self.queue.village.name}"


class UnitUnlockQueue(models.Model):
    """One per village — unit-unlock research happens one at a time, FIFO, independent
    of any RecruitmentQueue."""

    id = models.AutoField(primary_key=True)
    village = models.OneToOneField(
        "village.Village",
        on_delete=models.CASCADE,
        related_name="unlock_queue",
    )

    def __str__(self):
        return f"Unit unlock queue for {self.village.name}"

    def start_next_queued_item(self) -> None:
        """Start the next pending unlock research, if none is active."""
        if self.items.filter(finish_time__isnull=False).exists():
            return

        next_item = self.items.filter(finish_time__isnull=True).first()
        if next_item is None:
            return

        smithy = self.village.get_building_by_type("smithy")
        if smithy is None:
            next_item.delete()
            return

        smithy.start_queued_research(next_item)


class UnitUnlockQueueItem(models.Model):
    """One unlock-research order for a single unit_type — no quantity/completed
    counters, unlike RecruitmentQueueItem, since unlocking is a one-time event."""

    id = models.AutoField(primary_key=True)
    queue = models.ForeignKey(
        UnitUnlockQueue,
        on_delete=models.CASCADE,
        related_name="items",
    )
    unit_type = models.CharField(max_length=100)
    queued_at = models.DateTimeField(auto_now_add=True)
    finish_time = models.DateTimeField(null=True, blank=True)
    celery_task_id = models.CharField(max_length=255, null=True, blank=True)

    class Meta:
        ordering = ["queued_at", "id"]

    def __str__(self):
        return f"unlock {self.unit_type} in {self.queue.village.name}"
