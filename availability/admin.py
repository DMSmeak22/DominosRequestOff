from django.contrib import admin

from .models import Availability


@admin.register(Availability)
class AvailabilityAdmin(admin.ModelAdmin):
    list_display = ("employee", "day", "is_available", "start_time", "end_time")
    list_filter = ("day", "is_available")
