from django.contrib import admin

from .models import TimeOffRequest


@admin.register(TimeOffRequest)
class TimeOffRequestAdmin(admin.ModelAdmin):
    list_display = (
        "employee",
        "date_requested",
        "status",
        "submitted_at",
        "reviewed_by",
    )
    list_filter = ("status", "date_requested")
    search_fields = ("employee__user__username", "employee__preferred_name", "reason")
