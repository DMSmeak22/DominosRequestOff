from django.contrib import admin
from .models import EmployeeProfile, Availability, TimeOffRequest

# Register your models here.
admin.site.register(EmployeeProfile)
admin.site.register(Availability)
admin.site.register(TimeOffRequest)
