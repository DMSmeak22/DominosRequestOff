from django.contrib import admin
from .models import EmployeeProfile, Availability, TimeOffRequest, WeeklySchedule, ScheduledShift

# Register your models here.
admin.site.register(EmployeeProfile)
admin.site.register(Availability)
admin.site.register(TimeOffRequest)
admin.site.register(WeeklySchedule)
admin.site.register(ScheduledShift)
