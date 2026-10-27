from django.urls import path

from .views import manage_requests_view, request_off_view, update_request_status_view

app_name = "timeoff"

urlpatterns = [
    path("", request_off_view, name="list"),
    path("manage/", manage_requests_view, name="manage"),
    path(
        "<int:request_id>/<str:status>/",
        update_request_status_view,
        name="update_status",
    ),
]
