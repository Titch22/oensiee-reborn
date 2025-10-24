# Create your views here.
from typing import Any

from django.shortcuts import get_object_or_404
from django.views.generic import ListView
from django.views.generic import TemplateView

from .forms import VillageNameForm
from .models import Village


class VillageListView(ListView):
    model = Village
    template_name = "village/village_list.html"
    context_object_name = "villages"

    def get_queryset(self):
        user = self.request.user
        return user.villages.all()


village_list = VillageListView.as_view()


class VillageDetailView(TemplateView):
    template_name = "village/village_detail.html"

    def post(self, request, *args, **kwargs):
        village_id = self.kwargs.get("village_id")
        world_id = self.kwargs.get("world_id")
        village = get_object_or_404(Village, id=village_id, world__id=world_id)
        village_form = VillageNameForm(request.POST, instance=village)
        if village_form.is_valid():
            village_form.save()
        return self.get(request, *args, **kwargs)

    def get_context_data(self, **kwargs) -> dict[str, Any]:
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
        village_form = VillageNameForm(instance=village)
        context["village_form"] = village_form
        return context


village_detail_view = VillageDetailView.as_view()
