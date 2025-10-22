from django.urls import path

from .views import world_detail_view

app_name = "world"
urlpatterns = [
    path("<str:id>/", view=world_detail_view, name="detail"),
]
