from django.contrib import admin

from .models import EmployeeProfile


@admin.register(EmployeeProfile)
class EmployeeProfileAdmin(admin.ModelAdmin):
    exclude = ("clock_employee_id", "clock_pin_hash")

    def has_delete_permission(self, request, obj=None):
        return False

    list_display = ("employee_id", "user", "role", "first_login_completed")
    list_filter = ("role", "first_login_completed")
    search_fields = ("employee_id", "user__username", "user__first_name", "user__last_name")
