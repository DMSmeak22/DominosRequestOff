from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from django.contrib.auth.models import User

from .forms import (
    PolicyAdminAuthenticationForm,
    PolicyAdminPasswordChangeForm,
    PolicyAdminUserCreationForm,
)

from .models import EmployeeProfile

admin.site.login_form = PolicyAdminAuthenticationForm
admin.site.unregister(User)


@admin.register(User)
class PolicyUserAdmin(UserAdmin):
    add_form = PolicyAdminUserCreationForm
    change_password_form = PolicyAdminPasswordChangeForm


@admin.register(EmployeeProfile)
class EmployeeProfileAdmin(admin.ModelAdmin):
    exclude = ("clock_employee_id", "clock_pin_hash")

    # Disable employee-profile deletion through Django admin.
    # Inputs: self: profile admin; request: admin HttpRequest; obj: optional profile; neither changes the result.
    # Output: Returns False so account removal must use the application workflow.
    def has_delete_permission(self, request, obj=None):
        return False

    list_display = ("employee_id", "user", "role", "first_login_completed")
    list_filter = ("role", "first_login_completed")
    search_fields = (
        "employee_id",
        "user__username",
        "user__first_name",
        "user__last_name",
    )
