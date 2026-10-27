from django.contrib import admin

from .models import ScheduledShift, WeeklySchedule


class ScheduledShiftInline(admin.TabularInline):
    model = ScheduledShift
    extra = 0


@admin.register(WeeklySchedule)
class WeeklyScheduleAdmin(admin.ModelAdmin):
    list_display = ("week_start", "published", "published_at")
    readonly_fields = (
        "week_start",
        "published",
        "published_at",
        "revision",
        "published_revision",
        "updated_at",
    )

    # Disable schedule creation through Django admin.
    # Inputs: self: schedule admin; request: admin HttpRequest.
    # Output: Returns False so schedule creation uses the revision-aware builder.
    def has_add_permission(self, request):
        return False

    # Disable schedule edits through Django admin.
    # Inputs: self: schedule admin; request: admin HttpRequest; obj: optional WeeklySchedule.
    # Output: Returns False so edits use the builder validation and revision checks.
    def has_change_permission(self, request, obj=None):
        return False

    # Disable schedule deletion through Django admin.
    # Inputs: self: schedule admin; request: admin HttpRequest; obj: optional WeeklySchedule.
    # Output: Returns False to protect schedule records and published history.
    def has_delete_permission(self, request, obj=None):
        return False
