# Create your views here.

from django.contrib.auth.mixins import LoginRequiredMixin
from django.shortcuts import get_object_or_404
from django.shortcuts import redirect
from django.views import View
from django.views.generic import TemplateView

from .models import Village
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

    def dispatch(self, request, *args, **kwargs):
        world_id = self.kwargs.get("id")
        world = get_object_or_404(World, id=world_id)
        if (
            self.request.GET.get("join", False)
            and self.request.user not in world.users.all()
        ):
            self.template_name = "world/world_join.html"
            return super().dispatch(request, *args, **kwargs)

        if self.request.user not in world.users.all():
            return redirect("world:home")

        return super().dispatch(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        world_id = self.kwargs.get("id")
        world = get_object_or_404(World, id=world_id)
        context["world"] = world

        if (
            self.request.GET.get("join", False)
            and self.request.user not in world.users.all()
        ):
            self.template_name = "world/world_join.html"

        return context


world_detail_view = WorldView.as_view()


class WorldJoinView(LoginRequiredMixin, View):
    def get(self, request, *args, **kwargs):
        world_id = kwargs.get("id")
        world = get_object_or_404(World, id=world_id)
        if not world.users.filter(id=request.user.id).exists():
            world.users.add(request.user)
            Village.objects.create(
                owner=request.user,
                world=world,
                name=f"{request.user.username}'s Village",
            )
        return redirect("world:detail", id=world_id)


world_join_view = WorldJoinView.as_view()


class WorldListView(TemplateView, LoginRequiredMixin):
    template_name = "templates/world/world_list.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        worlds = World.objects.all()
        context["worlds"] = worlds
        return context
