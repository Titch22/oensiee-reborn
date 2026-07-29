# Create your views here.

import json

from django.contrib.auth.mixins import LoginRequiredMixin
from django.shortcuts import get_object_or_404
from django.shortcuts import redirect
from django.urls import reverse
from django.views import View
from django.views.generic import TemplateView

from oensiee.village.models import Village

from .models import World


class WorldList(LoginRequiredMixin, TemplateView):
    template_name = "world/world_list.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)

        worlds = World.objects.all()

        context["worlds"] = worlds

        return context


world_list = WorldList.as_view()


class WorldView(LoginRequiredMixin, TemplateView):
    template_name = "world/world_detail.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        world_id = self.kwargs.get("id")
        world = get_object_or_404(World, id=world_id)
        if not world.player_has_village(self.request.user):
            self.template_name = "world/world_join.html"

        context["world"] = world

        return context


world_detail_view = WorldView.as_view()


class WorldJoinView(LoginRequiredMixin, View):
    def get(self, request, *args, **kwargs):
        world_id = kwargs.get("id")
        world = get_object_or_404(World, id=world_id)
        if not world.player_has_village(request.user):
            Village.objects.create(
                owner=request.user,
                world=world,
                name=f"{request.user.username}'s Village",
            )
        return redirect("world:detail", id=world_id)


world_join_view = WorldJoinView.as_view()


class WorldMapView(LoginRequiredMixin, TemplateView):
    template_name = "world/world_map.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        world_id = self.kwargs.get("id")
        world = get_object_or_404(World, id=world_id)
        current_user_id = self.request.user.id

        villages_data = []
        my_villages = []
        villages = world.villages.all()
        for v in villages:
            is_mine = v.owner_id == current_user_id
            entry = {
                "x": v.x,
                "y": v.y,
                "name": v.name,
                "owner": v.owner.username if v.owner else None,
                "is_mine": is_mine,
            }
            if is_mine:
                entry["url"] = reverse(
                    "village:detail",
                    kwargs={"world_id": world.id, "village_id": v.id},
                )
                my_villages.append(
                    {
                        "id": v.id,
                        "name": v.name,
                        "send_troops_url": reverse(
                            "village:send_troops",
                            kwargs={"world_id": world.id, "village_id": v.id},
                        ),
                    },
                )
            villages_data.append(entry)

        context["world"] = world
        context["villages_data"] = villages_data
        context["my_villages"] = my_villages

        return context


world_map_view = WorldMapView.as_view()


class WorldListView(TemplateView, LoginRequiredMixin):
    template_name = "templates/world/world_list.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        worlds = World.objects.all()
        context["worlds"] = worlds
        return context
