# Create your views here.
from typing import Any

from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib import messages
from django.http import Http404
from django.shortcuts import get_object_or_404
from django.shortcuts import redirect
from django.templatetags.static import static
from django.utils.translation import gettext_lazy as _
from django.views import View
from django.views.generic import ListView
from django.views.generic import TemplateView
from django.views.generic.base import ContextMixin

from .forms import VillageNameForm
from .helpers import format_timedelta
from .models import BUILDING_NAMES
from .models import MAX_CONSTRUCTION_QUEUE_SIZE
from .models import MAX_RECRUITMENT_QUEUE_SIZE
from .models import RECRUITABLE_UNITS
from .models import UNIT_IMAGES
from .models import UNIT_NAMES
from .models import UNIT_PARAMETERS
from .models import BaseRecruitmentBuilding
from .models import Village


def _unit_image_url(unit_type: str) -> str | None:
    path = UNIT_IMAGES.get(unit_type)
    return static(path) if path else None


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

        buildings = village.get_buildings()
        buildings_by_type = {b.building_type: b for b in buildings.values()}
        farm = buildings_by_type.get("farm")
        warehouse = buildings_by_type.get("warehouse")
        context["farm_capacity"] = farm.get_capacity() if farm else 0
        context["warehouse_capacity"] = warehouse.get_capacity() if warehouse else 1000
        context["current_population"] = village.get_population()
        context["production_rates"] = village.get_production_rates()

        queue_items = list(village.queue.items.all())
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

        context["troops"] = [
            {
                "unit_type": troop.unit_type,
                "name": str(UNIT_NAMES.get(troop.unit_type, troop.unit_type)),
                "image": _unit_image_url(troop.unit_type),
                "count": troop.count,
            }
            for troop in village.troops.filter(count__gt=0).order_by("unit_type")
        ]

        training_queue = []
        for recruitment_queue in village.recruitment_queues.all():
            building = buildings_by_type.get(recruitment_queue.building_type)
            for position, item in enumerate(recruitment_queue.items.all(), start=1):
                entry = {
                    "queue_item_id": item.id,
                    "building_type": recruitment_queue.building_type,
                    "building_name": str(
                        BUILDING_NAMES.get(recruitment_queue.building_type, recruitment_queue.building_type),
                    ),
                    "name": str(UNIT_NAMES.get(item.unit_type, item.unit_type)),
                    "image": _unit_image_url(item.unit_type),
                    "completed": item.completed,
                    "quantity": item.quantity,
                    "position": position,
                    "is_active": item.next_completion_time is not None,
                    "finish_time_iso": None,
                    "total_seconds": None,
                }
                if building:
                    entry["total_seconds"] = int(building.get_training_time(item.unit_type).total_seconds())
                if item.next_completion_time:
                    entry["finish_time_iso"] = item.next_completion_time.isoformat()
                training_queue.append(entry)

        context["training_queue"] = training_queue
        context["max_recruitment_queue_size"] = MAX_RECRUITMENT_QUEUE_SIZE
        return context


class VillageListView(LoginRequiredMixin, ListView):
    model = Village
    template_name = "village/village_list.html"
    context_object_name = "villages"

    def get_queryset(self):
        user = self.request.user
        return user.villages.all()


village_list = VillageListView.as_view()


class UnitsOverviewView(LoginRequiredMixin, TemplateView):
    template_name = "village/units_overview.html"

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        context["units"] = [
            {
                "unit_type": unit_type,
                "name": str(UNIT_NAMES.get(unit_type, unit_type)),
                "image": _unit_image_url(unit_type),
                "wood": unit.wood,
                "clay": unit.clay,
                "iron": unit.iron,
                "pop": unit.pop,
                "attack": unit.attack,
                "defense": unit.defense,
                "defense_cavalry": unit.defense_cavalry,
                "defense_archer": unit.defense_archer,
                "speed": unit.speed,
                "haul": unit.haul,
                "training_time": format_timedelta(unit.base_recruit_time),
            }
            for unit_type, unit in UNIT_PARAMETERS.items()
        ]
        return context


units_overview_view = UnitsOverviewView.as_view()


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
        context["columns"] = village.build_table_columns()

        context["rows"] = [
            b.build_table_row(
                farm_capacity=context["farm_capacity"],
                current_population=context["current_population"],
            )
            for b in buildings.values()
        ]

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

        recruitable_units = []
        recruit_hint = None
        if isinstance(building, BaseRecruitmentBuilding):
            if building.current_level <= 0:
                recruit_hint = _("This building must be built before you can recruit troops here.")
            for unit_type in building.get_recruitable_units():
                unit = UNIT_PARAMETERS[unit_type]
                recruitable_units.append(
                    {
                        "unit_type": unit_type,
                        "name": str(UNIT_NAMES.get(unit_type, unit_type)),
                        "image": _unit_image_url(unit_type),
                        "wood": unit.wood,
                        "clay": unit.clay,
                        "iron": unit.iron,
                        "pop": unit.pop,
                        "attack": unit.attack,
                        "defense": unit.defense,
                        "defense_cavalry": unit.defense_cavalry,
                        "defense_archer": unit.defense_archer,
                        "speed": unit.speed,
                        "haul": unit.haul,
                        "training_time": format_timedelta(building.get_training_time(unit_type)),
                        "max_quantity": building.get_max_recruitable(unit_type),
                    },
                )
        context["recruitable_units"] = recruitable_units
        context["recruit_hint"] = recruit_hint
        context["population_remaining"] = max(0, context["farm_capacity"] - context["current_population"])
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
    def post(self, request, *args, **kwargs):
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


_RECRUIT_ERRORS = {
    "building_not_built": _("Build this building first."),
    "invalid_quantity": _("Enter a quantity greater than zero."),
    "unknown_unit": _("Unknown unit type."),
    "queue_full": _("The recruitment queue is full."),
    "not_enough_wood": _("Not enough wood."),
    "not_enough_clay": _("Not enough clay."),
    "not_enough_iron": _("Not enough iron."),
    "not_enough_population": _("Not enough population capacity. Upgrade your Farm first."),
}


class RecruitTroopsView(View, VillageMixin):
    def post(self, request, *args, **kwargs):
        village = self.get_context_data(**kwargs)["village"]
        building_type = kwargs.get("building_type")
        building = village.get_building_by_type(building_type)

        if not building or not isinstance(building, BaseRecruitmentBuilding):
            messages.error(request, _("Building not found."))
            return redirect("village:detail", world_id=village.world.id, village_id=village.id)

        any_submitted = False
        for unit_type in RECRUITABLE_UNITS.get(building_type, []):
            raw_quantity = request.POST.get(f"quantity_{unit_type}", "").strip()
            if not raw_quantity:
                continue
            any_submitted = True
            try:
                quantity = int(raw_quantity)
            except ValueError:
                messages.error(request, _("Invalid quantity for %s.") % UNIT_NAMES.get(unit_type, unit_type))
                continue

            can, reason = building.can_recruit(unit_type, quantity)
            if can:
                building.do_recruit(unit_type, quantity)
                messages.success(
                    request,
                    _("%(quantity)d %(unit)s queued for training.")
                    % {"quantity": quantity, "unit": UNIT_NAMES.get(unit_type, unit_type)},
                )
            else:
                error_msg = _RECRUIT_ERRORS.get(reason) or _("Cannot recruit: unknown error.")
                messages.error(request, f"{UNIT_NAMES.get(unit_type, unit_type)}: {error_msg}")

        if not any_submitted:
            messages.error(request, _("Enter a quantity for at least one unit."))

        return redirect(
            "village:building_detail",
            world_id=village.world.id,
            village_id=village.id,
            building_type=building_type,
        )


recruit_troops_view = RecruitTroopsView.as_view()
