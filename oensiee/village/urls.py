from django.urls import path

from .views import building_detail_view
from .views import cancel_queue_item_view
from .views import combat_report_detail_view
from .views import combat_reports_view
from .views import mark_reports_seen_view
from .views import recall_stationed_troops_view
from .views import recruit_troops_view
from .views import research_unit_view
from .views import send_troops_view
from .views import units_overview_view
from .views import upgrade_building_view
from .views import village_detail_view
from .views import village_list

app_name = "village"
urlpatterns = [
    path("", view=village_list, name="village_list"),
    path("units/", view=units_overview_view, name="units"),
    path(
        "recall/<int:origin_village_id>/<int:stationed_at_village_id>/",
        view=recall_stationed_troops_view,
        name="recall_troops",
    ),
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
    path(
        "<str:world_id>/<str:village_id>/research/",
        view=research_unit_view,
        name="research_unit",
    ),
    path(
        "<str:world_id>/<str:village_id>/send/",
        view=send_troops_view,
        name="send_troops",
    ),
    path(
        "<str:world_id>/<str:village_id>/reports/",
        view=combat_reports_view,
        name="combat_reports",
    ),
    path(
        "<str:world_id>/<str:village_id>/reports/mark-seen/",
        view=mark_reports_seen_view,
        name="mark_reports_seen",
    ),
    path(
        "<str:world_id>/<str:village_id>/reports/<int:report_id>/",
        view=combat_report_detail_view,
        name="combat_report_detail",
    ),
]
