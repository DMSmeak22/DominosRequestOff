from django.urls import path

from .views import availability_overview_view, availability_view

app_name = "availability"

urlpatterns = [
    path("", availability_view, name="edit"),
    path("overview/", availability_overview_view, name="overview"),
]
