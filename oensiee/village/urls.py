from django.urls import path

from .views import building_detail_view
from .views import cancel_queue_item_view
from .views import recruit_troops_view
from .views import units_overview_view
from .views import upgrade_building_view
from .views import village_detail_view
from .views import village_list

app_name = "village"
urlpatterns = [
    path("", view=village_list, name="village_list"),
    path("units/", view=units_overview_view, name="units"),
    path("<str:world_id>/<str:village_id>/", view=village_detail_view, name="detail"),
    path(
        "<str:world_id>/<str:village_id>/upgrade/<str:building_type>/",
        view=upgrade_building_view,
        name="upgrade",
    ),
    path(
        "<str:world_id>/<str:village_id>/cancel/<int:queue_item_id>/",
        view=cancel_queue_item_view,
        name="cancel_upgrade",
    ),
    path(
        "<str:world_id>/<str:village_id>/building/<str:building_type>/",
        view=building_detail_view,
        name="building_detail",
    ),
    path(
        "<str:world_id>/<str:village_id>/recruit/<str:building_type>/",
        view=recruit_troops_view,
        name="recruit",
    ),
]
