# Create your views here.
from typing import Any

from django.shortcuts import get_object_or_404
from django.shortcuts import redirect
from django.views import View
from django.views.generic import ListView
from django.views.generic import TemplateView
from django.views.generic.base import ContextMixin

from .forms import VillageNameForm
from .models import Village


class VillageMixin(ContextMixin):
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


class VillageListView(ListView):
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
        context["rows"] = [
            building.build_table_row() for building in village.get_buildings().values()
        ]
        context["columns"] = [
            {
                "label": "Building",
                "key": "building_type",
            },
            {
                "label": "Level",
                "key": "current_level",
            },
            {
                "label": "Wood",
                "key": "wood",
            },
            {
                "label": "Clay",
                "key": "clay",
            },
            {
                "label": "Iron",
                "key": "iron",
            },
            {
                "label": "Pop",
                "key": "pop",
            },
            {
                "label": "Upgrade Time",
                "key": "upgrade_time",
            },
            {
                "label": "Actions",
                "key": "upgrade_button",
            },
        ]
        print(context["columns"])
        for row in context["rows"]:
            print(row)
        return context


village_detail_view = VillageDetailView.as_view()


class UpgradeBuildingView(View, VillageMixin):
    def get(self, request, *args, **kwargs):
        village = self.get_context_data(**kwargs)["village"]
        building_type = kwargs.get("building_type")
        building = village.get_building(building_type)

        if building:
            # Proceed with the upgrade logic
            print("todo upgrade logic here")
        else:
            # Handle the case where the building does not exist
            print("this should not happen")
        return redirect(
            "village:detail",
            world_id=village.world.id,
            village_id=village.id,
        )


upgrade_building_view = UpgradeBuildingView.as_view()
