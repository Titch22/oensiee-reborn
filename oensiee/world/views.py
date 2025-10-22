# Create your views here.

from django.contrib.auth.mixins import LoginRequiredMixin
from django.shortcuts import get_object_or_404
from django.views.generic import TemplateView

from .models import World


class Home(LoginRequiredMixin, TemplateView):
    template_name = "pages/home.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)

        worlds = World.objects.all()

        context["worlds"] = worlds

        return context


home = Home.as_view()


class WorldView(LoginRequiredMixin, TemplateView):
    template_name = "world/world_detail.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        world_id = self.kwargs.get("id")
        world = get_object_or_404(World, id=world_id)
        context["world"] = world

        if self.request.GET.get("join", False) and self.request.user not in world.users.all():
            self.template_name = "world/world_join.html"

        return context


world_detail_view = WorldView.as_view()


class WorldListView(TemplateView, LoginRequiredMixin):
    template_name = "templates/world/world_list.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        worlds = World.objects.all()
        context["worlds"] = worlds
        return context
