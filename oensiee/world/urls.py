from django.urls import path

from .views import world_detail_view
from .views import world_join_view
from .views import world_list
from .views import world_map_view

app_name = "world"
urlpatterns = [
    path("", view=world_list, name="world_list"),
    path("<str:id>/", view=world_detail_view, name="detail"),
    path("<str:id>/join/", view=world_join_view, name="join"),
    path("<str:id>/map/", view=world_map_view, name="map"),
]
