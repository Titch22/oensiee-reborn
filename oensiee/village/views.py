# Create your views here.
from typing import Any

from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib import messages
from django.db.models import Q
from django.http import Http404
from django.shortcuts import get_object_or_404
from django.shortcuts import redirect
from django.shortcuts import render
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
from .models import MAX_UNLOCK_QUEUE_SIZE
from .models import RECRUITABLE_UNITS
from .models import UNIT_IMAGES
from .models import UNIT_NAMES
from .models import UNIT_PARAMETERS
from .models import BaseRecruitmentBuilding
from .models import CombatReport
from .models import StationedTroop
from .models import Village
from .utils import _army_haul_capacity
from .utils import _create_movement


def _unit_image_url(unit_type: str) -> str | None:
    path = UNIT_IMAGES.get(unit_type)
    return static(path) if path else None


def _movement_entry(movement, reveal_details: bool = True) -> dict[str, Any]:
    """Format a movement for display. `reveal_details=False` (incoming movements at the
    destination village) deliberately omits everything but the arrival countdown — the
    defender shouldn't know what's coming, where from, or whether it's an attack or
    support, until it actually lands."""
    total_seconds = int((movement.arrival_time - movement.departed_at).total_seconds())
    entry = {
        "id": movement.id,
        "arrival_time_iso": movement.arrival_time.isoformat(),
        "origin_name": movement.origin_village.name,
        "total_seconds": total_seconds,
    }
    if reveal_details:
        entry.update(
            {
                "movement_type": movement.movement_type,
                "destination_name": movement.destination_village.name,
                "units": [
                    {
                        "unit_type": unit.unit_type,
                        "name": str(UNIT_NAMES.get(unit.unit_type, unit.unit_type)),
                        "image": _unit_image_url(unit.unit_type),
                        "quantity": unit.quantity,
                    }
                    for unit in movement.units.all()
                ],
            },
        )
    return entry


def _group_stationed_troops(queryset, other_village_field: str) -> list[dict[str, Any]]:
    """Group StationedTroop rows (all sharing the same origin/stationed_at pair) into one
    entry per pair with a nested unit list, for a single "Send back" button per stack.
    """
    groups: dict[int, dict[str, Any]] = {}
    for stationed in queryset:
        other_village = getattr(stationed, other_village_field)
        group = groups.setdefault(
            other_village.id,
            {
                "origin_village_id": stationed.origin_village_id,
                "stationed_at_village_id": stationed.stationed_at_village_id,
                "other_village_name": other_village.name,
                "units": [],
            },
        )
        group["units"].append(
            {
                "unit_type": stationed.unit_type,
                "name": str(UNIT_NAMES.get(stationed.unit_type, stationed.unit_type)),
                "image": _unit_image_url(stationed.unit_type),
                "count": stationed.count,
            },
        )
    return list(groups.values())


def _format_army(army: dict[str, int] | None) -> list[dict[str, Any]] | None:
    if army is None:
        return None
    return [
        {
            "unit_type": unit_type,
            "name": str(UNIT_NAMES.get(unit_type, unit_type)),
            "image": _unit_image_url(unit_type),
            "quantity": quantity,
        }
        for unit_type, quantity in army.items()
        if quantity
    ]


def _format_spy_intel(intel: dict) -> dict:
    return {
        "buildings": [
            {"name": str(BUILDING_NAMES.get(building_type, building_type)), "level": level}
            for building_type, level in intel["buildings"].items()
        ],
        "resources": intel["resources"],
        "troops": _format_army(intel["troops"]),
    }


def _is_scout_only_survival(report: CombatReport) -> bool:
    """True when the attack was otherwise a total loss — every non-scout unit sent was
    wiped — but at least one scout survived and reported back. A distinct outcome from a
    plain defeat: the assault failed, but the trip wasn't wasted."""
    if report.movement_type != "attack" or not report.spy_intel:
        return False
    remaining = report.remaining_attacker or {}
    return not any(count for unit_type, count in remaining.items() if unit_type != "scout")


def _report_outcome(report: CombatReport, direction: str) -> bool | None:
    """Whether the viewing village won this battle, or None if not an attack report.

    The attacker winning is a defeat from the defending village's own point of view, so
    the raw "did the attacker win" result is flipped when direction == "received".
    """
    if report.movement_type != "attack" or report.remaining_defender is None:
        return None
    attacker_won = sum(report.remaining_defender.values()) == 0
    return attacker_won if direction == "sent" else not attacker_won


def _report_summary(report: CombatReport, village: Village) -> dict[str, Any]:
    """Compact list-row formatting — no unit/resource detail, just enough to identify the
    report and link to its full CombatReportDetailView page."""
    direction = "sent" if report.origin_village_id == village.id else "received"
    is_seen = report.seen_attacker if direction == "sent" else report.seen_defender
    return {
        "id": report.id,
        "movement_type": report.movement_type,
        "direction": direction,
        "origin_name": report.origin_village.name,
        "destination_name": report.destination_village.name,
        "arrival_time": report.arrival_time,
        "my_victory": _report_outcome(report, direction),
        "is_seen": is_seen,
        "has_spy_intel": bool(report.spy_intel) and direction == "sent",
        "scouted_only": direction == "sent" and _is_scout_only_survival(report),
    }


def _report_entry(report: CombatReport, village: Village) -> dict[str, Any]:
    """Full detail formatting for CombatReportDetailView."""
    direction = "sent" if report.origin_village_id == village.id else "received"

    # A totally-wiped-out attacker learns nothing about what defended the village — no
    # scouting report for a failed attack, so hide the defender's army entirely (starting
    # composition and remaining, not even a "0 troops" reveal) from the attacker's own
    # view of this report.
    attacker_wiped = report.movement_type == "attack" and not any((report.remaining_attacker or {}).values())
    hide_defender_info = direction == "sent" and attacker_wiped

    spy_intel = None
    if report.spy_intel and direction == "sent":
        spy_intel = _format_spy_intel(report.spy_intel)

    return {
        "id": report.id,
        "movement_type": report.movement_type,
        "direction": direction,
        "origin_name": report.origin_village.name,
        "destination_name": report.destination_village.name,
        "arrival_time": report.arrival_time,
        "my_victory": _report_outcome(report, direction),
        "scouted_only": direction == "sent" and _is_scout_only_survival(report),
        "units_sent": _format_army(report.units_sent),
        "defender_army_before": None if hide_defender_info else _format_army(report.defender_army_before),
        "remaining_attacker": _format_army(report.remaining_attacker),
        "remaining_defender": None if hide_defender_info else _format_army(report.remaining_defender),
        "defense_bonus_percent": (
            None if hide_defender_info else round((report.defense_multiplier - 1) * 100)
        ),
        "wood": report.wood,
        "clay": report.clay,
        "iron": report.iron,
        "spy_intel": spy_intel,
    }


class VillageMixin(LoginRequiredMixin, ContextMixin):
    def get_village(self) -> Village:
        """Look up the owned village from the URL kwargs, with no extra context built.

        Use this directly (instead of get_context_data()) in POST-only/action views that
        just need the Village object to validate against and redirect afterward — building
        the full dashboard context (buildings, queue, troops, movements...) only to throw
        it away is wasteful.
        """
        return get_object_or_404(
            Village,
            id=self.kwargs.get("village_id"),
            world__id=self.kwargs.get("world_id"),
            owner=self.request.user,
        )

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        village = self.get_village()
        context["village"] = village

        buildings = village.get_buildings()
        buildings_by_type = {b.building_type: b for b in buildings.values()}
        farm = buildings_by_type.get("farm")
        warehouse = buildings_by_type.get("warehouse")
        context["farm_capacity"] = farm.get_capacity() if farm else 0
        context["warehouse_capacity"] = warehouse.get_capacity() if warehouse else 1000
        context["current_population"] = village.get_population()
        context["production_rates"] = village.get_production_rates()
        context["unseen_reports_count"] = village.get_unseen_reports_count()
        context["power_points"] = village.get_power_points()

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
                "haul": UNIT_PARAMETERS[troop.unit_type].haul,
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

        research_queue = []
        smithy = buildings_by_type.get("smithy")
        for position, item in enumerate(village.unlock_queue.items.all(), start=1):
            entry = {
                "queue_item_id": item.id,
                "name": str(UNIT_NAMES.get(item.unit_type, item.unit_type)),
                "image": _unit_image_url(item.unit_type),
                "position": position,
                "is_active": item.finish_time is not None,
                "finish_time_iso": None,
                "total_seconds": None,
            }
            if smithy:
                entry["total_seconds"] = int(smithy.get_unlock_time(item.unit_type).total_seconds())
            if item.finish_time:
                entry["finish_time_iso"] = item.finish_time.isoformat()
            research_queue.append(entry)

        context["research_queue"] = research_queue
        context["max_unlock_queue_size"] = MAX_UNLOCK_QUEUE_SIZE

        context["outgoing_movements"] = [
            _movement_entry(movement)
            for movement in village.outgoing_movements.filter(resolved=False)
            .select_related("destination_village")
            .prefetch_related("units")
        ]
        context["incoming_movements"] = [
            _movement_entry(
                movement,
                # Our own troops coming home (a "return" leg) or support travelling
                # between two of our own villages — we already know what's in it. Anything
                # else (an enemy or ally's attack/support) stays hidden until it lands.
                reveal_details=(
                    movement.movement_type == "return" or movement.origin_village.owner_id == village.owner_id
                ),
            )
            for movement in village.incoming_movements.filter(resolved=False)
            .select_related("origin_village")
            .prefetch_related("units")
        ]
        context["stationed_elsewhere"] = _group_stationed_troops(
            village.troops_stationed_elsewhere.filter(count__gt=0)
            .select_related("stationed_at_village")
            .order_by("unit_type"),
            "stationed_at_village",
        )
        context["foreign_troops_here"] = _group_stationed_troops(
            village.foreign_troops_stationed.filter(count__gt=0)
            .select_related("origin_village")
            .order_by("unit_type"),
            "origin_village",
        )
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
        village = self.get_village()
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
                locked = unit_type not in village.unlocked_units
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
                        "locked": locked,
                    },
                )
        context["recruitable_units"] = recruitable_units
        context["recruit_hint"] = recruit_hint

        research_sections = []
        if building.building_type == "smithy":
            for section in building.get_research_sections():
                units = []
                for status in section["units"]:
                    unit = UNIT_PARAMETERS[status["unit_type"]]
                    units.append(
                        {
                            **status,
                            "name": str(UNIT_NAMES.get(status["unit_type"], status["unit_type"])),
                            "image": _unit_image_url(status["unit_type"]),
                            "wood": unit.unlock_wood,
                            "clay": unit.unlock_clay,
                            "iron": unit.unlock_iron,
                            "unlock_time": format_timedelta(building.get_unlock_time(status["unit_type"])),
                        },
                    )
                research_sections.append({**section, "units": units})
        context["research_sections"] = research_sections

        context["population_remaining"] = max(0, context["farm_capacity"] - context["current_population"])
        return context


building_detail_view = BuildingDetailView.as_view()


class CombatReportsView(TemplateView, VillageMixin):
    template_name = "village/combat_reports.html"

    def get_context_data(self, **kwargs) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        village = context["village"]
        reports = CombatReport.objects.filter(
            Q(origin_village=village) | Q(destination_village=village),
        ).select_related("origin_village", "destination_village")
        context["reports"] = [_report_summary(report, village) for report in reports]
        return context


combat_reports_view = CombatReportsView.as_view()


class CombatReportDetailView(TemplateView, VillageMixin):
    template_name = "village/combat_report_detail.html"

    def get_context_data(self, **kwargs) -> dict[str, Any]:
        # Look up the village and mark the report seen *before* building the rest of the
        # context, so the "unseen reports" badge in the shared header (built by
        # VillageMixin.get_context_data() below) already reflects this view.
        village = self.get_village()
        report = get_object_or_404(
            CombatReport.objects.select_related("origin_village", "destination_village"),
            Q(origin_village=village) | Q(destination_village=village),
            id=kwargs.get("report_id"),
        )
        if report.origin_village_id == village.id and not report.seen_attacker:
            CombatReport.objects.filter(id=report.id).update(seen_attacker=True)
            report.seen_attacker = True
        elif report.destination_village_id == village.id and not report.seen_defender:
            CombatReport.objects.filter(id=report.id).update(seen_defender=True)
            report.seen_defender = True

        context = super().get_context_data(**kwargs)
        context["report"] = _report_entry(report, village)
        return context


combat_report_detail_view = CombatReportDetailView.as_view()


class MarkReportsSeenView(View, VillageMixin):
    def post(self, request, *args, **kwargs):
        village = self.get_village()
        CombatReport.objects.filter(origin_village=village, seen_attacker=False).update(seen_attacker=True)
        CombatReport.objects.filter(destination_village=village, seen_defender=False).update(seen_defender=True)
        return redirect("village:combat_reports", world_id=village.world.id, village_id=village.id)


mark_reports_seen_view = MarkReportsSeenView.as_view()


# Shared by both action queues below — running out of wood/clay/iron/population means the
# same thing whether you're upgrading a building or recruiting troops. Each queue's
# "queue_full" message differs (construction vs. recruitment), so that one stays per-view.
_RESOURCE_ERRORS = {
    "not_enough_wood": _("Not enough wood."),
    "not_enough_clay": _("Not enough clay."),
    "not_enough_iron": _("Not enough iron."),
    "not_enough_population": _("Not enough population capacity. Upgrade your Farm first."),
}

_UPGRADE_ERRORS = {
    **_RESOURCE_ERRORS,
    "max_level": _("This building is already at its maximum level."),
    "queue_full": _("The construction queue is full."),
}


class UpgradeBuildingView(View, VillageMixin):
    def post(self, request, *args, **kwargs):
        village = self.get_village()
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
        village = self.get_village()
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
    **_RESOURCE_ERRORS,
    "building_not_built": _("Build this building first."),
    "invalid_quantity": _("Enter a quantity greater than zero."),
    "unknown_unit": _("Unknown unit type."),
    "unit_locked": _("This unit must be researched at the Smithy first."),
    "queue_full": _("The recruitment queue is full."),
}

_RESEARCH_ERRORS = {
    **_RESOURCE_ERRORS,
    "building_not_built": _("Build the Smithy first."),
    "unknown_unit": _("Unknown unit type."),
    "already_unlocked": _("This unit is already unlocked."),
    "already_researching": _("This unit is already being researched."),
    "queue_full": _("The research queue is full."),
}


class RecruitTroopsView(View, VillageMixin):
    def post(self, request, *args, **kwargs):
        village = self.get_village()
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


class ResearchUnitView(View, VillageMixin):
    def post(self, request, *args, **kwargs):
        village = self.get_village()
        smithy = village.get_building_by_type("smithy")

        if not smithy:
            messages.error(request, _("Smithy not found."))
            return redirect("village:detail", world_id=village.world.id, village_id=village.id)

        unit_type = request.POST.get("unit_type", "")
        can, reason = smithy.can_research(unit_type)
        if can:
            smithy.do_research(unit_type)
            messages.success(
                request,
                _("Research started for %s.") % UNIT_NAMES.get(unit_type, unit_type),
            )
        else:
            error_msg = _RESEARCH_ERRORS.get(reason) or _("Cannot research: missing requirement.")
            messages.error(request, f"{UNIT_NAMES.get(unit_type, unit_type)}: {error_msg}")

        return redirect(
            "village:building_detail",
            world_id=village.world.id,
            village_id=village.id,
            building_type="smithy",
        )


research_unit_view = ResearchUnitView.as_view()


class SendTroopsView(View, VillageMixin):
    def get(self, request, *args, **kwargs):
        context = self.get_context_data(**kwargs)
        # Pre-fill from the map's "send troops here" link (village:target_x/target_y).
        target_x = request.GET.get("target_x", "")
        target_y = request.GET.get("target_y", "")
        context["target_x"] = target_x
        context["target_y"] = target_y

        target_village_name = None
        if target_x and target_y:
            try:
                target_village = Village.objects.filter(
                    world=context["village"].world,
                    x=int(target_x),
                    y=int(target_y),
                ).first()
            except ValueError:
                target_village = None
            if target_village:
                target_village_name = target_village.name
        context["target_village_name"] = target_village_name

        return render(request, "village/send_troops.html", context)

    def post(self, request, *args, **kwargs):
        village = self.get_village()

        try:
            target_x = int(request.POST.get("target_x", ""))
            target_y = int(request.POST.get("target_y", ""))
        except ValueError:
            messages.error(request, _("Enter valid coordinates."))
            return self._redirect(village)

        movement_type = request.POST.get("movement_type")
        if movement_type not in ("attack", "support"):
            messages.error(request, _("Invalid movement type."))
            return self._redirect(village)

        destination = Village.objects.filter(world=village.world, x=target_x, y=target_y).first()
        if destination is None:
            messages.error(request, _("No village at these coordinates."))
            return self._redirect(village)

        if destination.id == village.id:
            messages.error(request, _("You cannot send troops to the same village."))
            return self._redirect(village)

        if movement_type == "attack" and destination.owner_id == village.owner_id:
            messages.error(request, _("You cannot attack your own village."))
            return self._redirect(village)

        quantities: dict[str, int] = {}
        for troop in village.troops.filter(count__gt=0):
            raw_quantity = request.POST.get(f"quantity_{troop.unit_type}", "").strip()
            if not raw_quantity:
                continue
            try:
                quantity = int(raw_quantity)
            except ValueError:
                continue
            if quantity <= 0:
                continue
            if quantity > troop.count:
                messages.error(
                    request,
                    _("Not enough %s.") % UNIT_NAMES.get(troop.unit_type, troop.unit_type),
                )
                return self._redirect(village)
            quantities[troop.unit_type] = quantity

        if not quantities:
            messages.error(request, _("Select at least one unit to send."))
            return self._redirect(village)

        wood = clay = iron = 0.0
        if movement_type == "support":
            try:
                wood = max(0.0, float(request.POST.get("wood", "") or 0))
                clay = max(0.0, float(request.POST.get("clay", "") or 0))
                iron = max(0.0, float(request.POST.get("iron", "") or 0))
            except ValueError:
                messages.error(request, _("Enter valid resource amounts."))
                return self._redirect(village)

            if wood > village.wood or clay > village.clay or iron > village.iron:
                messages.error(request, _("Not enough resources in the village."))
                return self._redirect(village)

            capacity = _army_haul_capacity(quantities)
            if wood + clay + iron > capacity:
                messages.error(
                    request,
                    _("The selected troops can't carry that many resources (capacity: %(capacity)d).")
                    % {"capacity": capacity},
                )
                return self._redirect(village)

        village.send_troops(destination, movement_type, quantities, wood=wood, clay=clay, iron=iron)
        messages.success(request, _("Troops sent."))
        return self._redirect(village)

    @staticmethod
    def _redirect(village):
        return redirect("village:detail", world_id=village.world.id, village_id=village.id)


send_troops_view = SendTroopsView.as_view()


class RecallStationedTroopsView(LoginRequiredMixin, View):
    def post(self, request, *args, **kwargs):
        origin_village = get_object_or_404(Village, id=kwargs.get("origin_village_id"))
        stationed_at_village = get_object_or_404(Village, id=kwargs.get("stationed_at_village_id"))

        if request.user.id not in {origin_village.owner_id, stationed_at_village.owner_id}:
            raise Http404("Not found.")

        stationed_troops = StationedTroop.objects.filter(
            origin_village=origin_village,
            stationed_at_village=stationed_at_village,
        )
        quantities = {troop.unit_type: troop.count for troop in stationed_troops if troop.count > 0}

        if quantities:
            _create_movement(
                stationed_at_village,
                origin_village,
                "return",
                quantities,
                stationed_at_village.world,
            )
            stationed_troops.delete()
            messages.success(request, _("Troops recalled."))
        else:
            messages.error(request, _("No troops to recall."))

        redirect_village = stationed_at_village if request.user.id == stationed_at_village.owner_id else origin_village
        return redirect("village:detail", world_id=redirect_village.world.id, village_id=redirect_village.id)


recall_stationed_troops_view = RecallStationedTroopsView.as_view()
