from django.urls import path

from .views import home
from .views import world_detail_view
from .views import world_join_view

app_name = "world"
urlpatterns = [
    path("", view=home, name="home"),
    path("<str:id>/", view=world_detail_view, name="detail"),
    path("<str:id>/join/", view=world_join_view, name="join"),
]
