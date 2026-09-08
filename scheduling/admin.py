from django.contrib import admin

from .models import ScheduledShift, WeeklySchedule


class ScheduledShiftInline(admin.TabularInline):
    model = ScheduledShift
    extra = 0


@admin.register(WeeklySchedule)
class WeeklyScheduleAdmin(admin.ModelAdmin):
    list_display = ("week_start", "published", "published_at")
    readonly_fields = ("week_start", "published", "published_at", "revision", "published_revision", "updated_at")

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
