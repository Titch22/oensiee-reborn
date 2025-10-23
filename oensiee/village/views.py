# Create your views here.
from typing import Any

from django.views.generic import ListView
from django.views.generic import TemplateView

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
    model = Village
    template_name = "village/village_detail.html"
    context_object_name = "village"

    def get_context_data(self, **kwargs) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        village_id = self.kwargs.get("village_id")
        world_id = self.kwargs.get("world_id")
        village = Village.objects.get(id=village_id, world__id=world_id)
        context["village"] = village
        return context


village_detail_view = VillageDetailView.as_view()
