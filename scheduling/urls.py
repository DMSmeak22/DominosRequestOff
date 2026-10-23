from django.urls import path

from .views import employee_schedule_view, schedule_builder_view, published_schedule_pdf

app_name = "scheduling"

urlpatterns = [
    path("", employee_schedule_view, name="employee"),
    path("builder/", schedule_builder_view, name="builder"),
    path("published.pdf", published_schedule_pdf, name="pdf"),
]
