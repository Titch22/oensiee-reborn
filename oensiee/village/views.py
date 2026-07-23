# Create your views here.
from typing import Any

from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib import messages
from django.http import Http404
from django.shortcuts import get_object_or_404
from django.shortcuts import redirect
from django.utils.translation import gettext_lazy as _
from django.views import View
from django.views.generic import ListView
from django.views.generic import TemplateView
from django.views.generic.base import ContextMixin

from .forms import VillageNameForm
from .models import BUILDING_NAMES
from .models import MAX_CONSTRUCTION_QUEUE_SIZE
from .models import Village


class VillageMixin(LoginRequiredMixin, ContextMixin):
    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        village_id = self.kwargs.get("village_id")
        world_id = self.kwargs.get("world_id")
        village = get_object_or_404(
            Village,
            id=village_id,
            world__id=world_id,
            owner=self.request.user,
        )
        context["village"] = village

        farm = village.get_building_by_type("farm")
        warehouse = village.get_building_by_type("warehouse")
        context["farm_capacity"] = farm.get_capacity() if farm else 0
        context["warehouse_capacity"] = warehouse.get_capacity() if warehouse else 1000
        context["current_population"] = village.get_population()
        context["production_rates"] = village.get_production_rates()
        return context


class VillageListView(LoginRequiredMixin, ListView):
    model = Village
    template_name = "village/village_list.html"
    context_object_name = "villages"

    def get_queryset(self):
        user = self.request.user
        return user.villages.all()


village_list = VillageListView.as_view()


class VillageDetailView(TemplateView, VillageMixin):
    template_name = "village/village_detail.html"

    def post(self, request, *args, **kwargs):
        village = self.get_context_data(**kwargs)["village"]
        village_form = VillageNameForm(request.POST, instance=village)
        if village_form.is_valid():
            village_form.save()
        return self.get(request, *args, **kwargs)

    def get_context_data(self, **kwargs) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        village = context["village"]
        village_form = VillageNameForm(instance=village)
        context["village_form"] = village_form
        buildings = village.get_buildings()
        buildings_by_type = {b.building_type: b for b in buildings.values()}
        farm_capacity = context["farm_capacity"]
        current_population = context["current_population"]
        context["columns"] = village.build_table_columns()

        queue_items = list(village.queue.items.all())

        context["rows"] = [
            b.build_table_row(
                farm_capacity=farm_capacity,
                current_population=current_population,
            )
            for b in buildings.values()
        ]

        construction_queue = []
        for position, item in enumerate(queue_items, start=1):
            building = buildings_by_type.get(item.building_type)
            entry = {
                "queue_item_id": item.id,
                "name": str(BUILDING_NAMES.get(item.building_type, item.building_type)),
                "current_level": item.target_level - 1,
                "next_level": item.target_level,
                "position": position,
                "is_active": item.finish_time is not None,
                "finish_time_iso": None,
                "total_seconds": None,
            }
            if building:
                # target_level - 1 is the level this item starts building from —
                # correct both for the active item and for later chained items.
                entry["total_seconds"] = int(building.get_build_time(item.target_level - 1).total_seconds())
            if item.finish_time:
                entry["finish_time_iso"] = item.finish_time.isoformat()
            construction_queue.append(entry)

        context["construction_queue"] = construction_queue
        context["queue_size"] = len(construction_queue)
        context["max_queue_size"] = MAX_CONSTRUCTION_QUEUE_SIZE
        return context


village_detail_view = VillageDetailView.as_view()


class BuildingDetailView(TemplateView, VillageMixin):
    template_name = "village/building_detail.html"

    def get_context_data(self, **kwargs) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        village = context["village"]
        building_type = kwargs.get("building_type")
        building = village.get_building_by_type(building_type)
        if building is None:
            raise Http404("Building not found.")

        params = building.get_parameters()

        requirements = []
        for req in params.requirements:
            req_building = village.get_building_by_type(req["building"])
            req_current_level = req_building.current_level if req_building else 0
            requirements.append(
                {
                    "name": str(BUILDING_NAMES.get(req["building"], req["building"])),
                    "level": req["level"],
                    "met": req_current_level >= req["level"],
                },
            )

        context["building"] = building
        context["building_name"] = BUILDING_NAMES.get(building.building_type, building.building_type)
        context["description"] = params.description
        context["information"] = params.information
        context["requirements"] = requirements
        context["level_table"] = building.get_level_table()
        context["misc_infos"] = building.misc_infos()
        return context


building_detail_view = BuildingDetailView.as_view()


_UPGRADE_ERRORS = {
    "max_level": _("This building is already at its maximum level."),
    "queue_full": _("The construction queue is full."),
    "not_enough_wood": _("Not enough wood."),
    "not_enough_clay": _("Not enough clay."),
    "not_enough_iron": _("Not enough iron."),
    "not_enough_population": _("Not enough population capacity. Upgrade your Farm first."),
}


class UpgradeBuildingView(View, VillageMixin):
    def get(self, request, *args, **kwargs):
        village = self.get_context_data(**kwargs)["village"]
        building_type = kwargs.get("building_type")
        building = village.get_building_by_type(building_type)

        if not building:
            messages.error(request, _("Building not found."))
        else:
            can, reason = building.can_upgrade()
            if can:
                building.do_upgrade()
                messages.success(request, _("Building upgraded successfully."))
            else:
                error_msg = _UPGRADE_ERRORS.get(reason) or _(
                    "Cannot upgrade: missing requirement."
                )
                messages.error(request, error_msg)

        return redirect(
            "village:detail",
            world_id=village.world.id,
            village_id=village.id,
        )


upgrade_building_view = UpgradeBuildingView.as_view()


class CancelQueueItemView(View, VillageMixin):
    def get(self, request, *args, **kwargs):
        village = self.get_context_data(**kwargs)["village"]
        queue_item_id = kwargs.get("queue_item_id")

        ok, reason = village.cancel_queue_item(queue_item_id)
        if ok:
            messages.success(request, _("Upgrade cancelled, resources refunded."))
        elif reason == "not_found":
            messages.error(request, _("Queued upgrade not found."))
        else:
            messages.error(request, _("Could not cancel this upgrade."))

        return redirect(
            "village:detail",
            world_id=village.world.id,
            village_id=village.id,
        )


cancel_queue_item_view = CancelQueueItemView.as_view()
