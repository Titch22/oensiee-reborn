from django.urls import path

from .views import village_detail_view
from .views import village_list

app_name = "village"
urlpatterns = [
    path("", view=village_list, name="village_list"),
    path("<str:world_id>/<str:village_id>/", view=village_detail_view, name="detail"),
]
