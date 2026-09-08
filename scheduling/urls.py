from django.urls import path

from .views import employee_schedule_view, schedule_builder_view

app_name = "scheduling"

urlpatterns = [
    path("", employee_schedule_view, name="employee"),
    path("builder/", schedule_builder_view, name="builder"),
]
