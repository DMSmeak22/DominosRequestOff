from django.contrib import admin
from .models import EmployeeProfile, Availability

# Register your models here.
admin.site.register(EmployeeProfile)
admin.site.register(Availability)

