# Create your views here.
from typing import Any

from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib import messages
from django.shortcuts import get_object_or_404
from django.shortcuts import redirect
from django.utils.translation import gettext_lazy as _
from django.views import View
from django.views.generic import ListView
from django.views.generic import TemplateView
from django.views.generic.base import ContextMixin

from .forms import VillageNameForm
from .models import BUILDING_NAMES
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
        farm = buildings.get("Farm")
        warehouse = buildings.get("Warehouse")
        farm_capacity = farm.get_capacity() if farm else 0
        current_population = village.get_population()
        context["warehouse_capacity"] = warehouse.get_capacity() if warehouse else 1000
        context["farm_capacity"] = farm_capacity
        context["current_population"] = current_population
        context["columns"] = village.build_table_columns()
        context["rows"] = [
            b.build_table_row(farm_capacity=farm_capacity, current_population=current_population)
            for b in buildings.values()
        ]
        context["upgrading_buildings"] = [
            {
                "name": str(BUILDING_NAMES.get(b.building_type, b.building_type)),
                "current_level": b.current_level,
                "next_level": b.current_level + 1,
                "finish_time_iso": b.upgrade_finished_time.isoformat(),
                "total_seconds": int(b.get_build_time().total_seconds()),
            }
            for b in buildings.values()
            if b.is_upgrading and b.upgrade_finished_time
        ]
        return context


village_detail_view = VillageDetailView.as_view()


_UPGRADE_ERRORS = {
    "already_upgrading": _("This building is already being upgraded."),
    "max_level": _("This building is already at its maximum level."),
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
