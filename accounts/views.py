from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.shortcuts import get_object_or_404, redirect, render
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.views.decorators.http import require_http_methods
from django.views.decorators.debug import sensitive_post_parameters
from django.views.decorators.cache import never_cache

from .decorators import general_manager_required, manager_required
from .forms import (
    EmployeeAccountCreationForm,
    EmployeeAccountUpdateForm,
    EmployeeProfileForm,
    PolicySetPasswordForm,
)
from .models import EmployeeProfile


# Explain the General Manager support process for a forgotten website password.
# Inputs: request: public GET/HEAD HttpRequest; no account or submitted credentials are needed.
# Output: Returns a standalone help page directing the employee to their General Manager.
@require_http_methods(["GET", "HEAD"])
def forgot_password_view(request):
    return render(request, "registration/forgot_password.html")


# Display or update the signed-in employee personal profile.
# Inputs: request: authenticated HttpRequest; POST supplies profile/contact fields; needs an EmployeeProfile.
# Output: Returns profile HTML or a dashboard redirect after saving and marking first-login completion.
@login_required
def profile_view(request):
    profile = get_object_or_404(EmployeeProfile, user=request.user)

    if request.method == "POST":
        form = EmployeeProfileForm(request.POST, instance=profile)
        if form.is_valid():
            with transaction.atomic():
                updated_profile = form.save()
                updated_profile.first_login_completed = True
                updated_profile.save(update_fields=["first_login_completed"])
            messages.success(request, "Your profile was updated.")
            return redirect("dashboard")
    else:
        form = EmployeeProfileForm(instance=profile)

    return render(
        request,
        "accounts/profile.html",
        {
            "form": form,
            "profile": profile,
        },
    )


# Display employee accounts to a signed-in manager.
# Inputs: request: authenticated manager HttpRequest; reads profiles that still have linked users.
# Output: Returns the employee-management HTML response with the account list.
@login_required
@manager_required
def employee_management_view(request):
    employees = (
        EmployeeProfile.objects.filter(user__isnull=False)
        .select_related("user")
        .order_by("user__username")
    )
    return render(
        request,
        "accounts/employee_management.html",
        {"employees": employees},
    )


# Display and process employee-account creation for a General Manager.
# Inputs: request: authenticated General Manager HttpRequest; POST contains creation-form fields.
# Output: Returns form HTML with errors or creates a user/profile and redirects to employee management.
@login_required
@general_manager_required
@sensitive_post_parameters("clock_pin", "password1", "password2")
def create_employee_view(request):
    if request.method == "POST":
        form = EmployeeAccountCreationForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, "Employee account created.")
            return redirect("employee_management")
    else:
        form = EmployeeAccountCreationForm()

    return render(request, "accounts/create_employee.html", {"form": form})


# Display or save permitted edits to an existing employee account.
# Inputs: request: authenticated manager HttpRequest with optional POST fields; user_id: target User primary key.
# Output: Returns edit HTML or a success redirect; locks records and raises 404/PermissionDenied for invalid access.
@login_required
@manager_required
@sensitive_post_parameters("clock_pin")
@transaction.atomic
def edit_employee_view(request, user_id):
    if request.method == "POST":
        list(EmployeeProfile.objects.select_for_update().filter(role="gen_man"))
    employee_user = get_object_or_404(User.objects.select_for_update(), pk=user_id)
    profile = employee_user.employeeprofile
    if employee_user.is_superuser and not request.user.is_superuser:
        raise PermissionDenied("Only a superuser can edit another superuser.")
    if not request.user.employeeprofile.is_general_manager and (
        profile.is_manager or employee_user.is_staff or employee_user.is_superuser
    ):
        raise PermissionDenied

    if request.method == "POST":
        form = EmployeeAccountUpdateForm(
            request.POST, instance=profile, actor=request.user
        )
        if form.is_valid():
            form.save()
            messages.success(request, "Employee account updated.")
            return redirect("employee_management")
    else:
        form = EmployeeAccountUpdateForm(instance=profile, actor=request.user)

    return render(
        request,
        "accounts/edit_employee.html",
        {"form": form, "employee_profile": profile},
    )


# Display and process a General Manager's password reset for another account.
# Inputs: request: General Manager GET/POST with new_password1/new_password2 on POST; user_id: target User primary key.
# Output: Returns reset-form HTML or a success redirect; validates/hashes the new password and rejects protected-account access.
@login_required
@general_manager_required
@sensitive_post_parameters("new_password1", "new_password2")
@require_http_methods(["GET", "POST"])
@never_cache
@transaction.atomic
def reset_employee_password_view(request, user_id):
    employee_user = get_object_or_404(User.objects.select_for_update(), pk=user_id)
    if employee_user == request.user:
        return redirect("password_change")
    if employee_user.is_superuser and not request.user.is_superuser:
        raise PermissionDenied(
            "Only a superuser can reset another superuser's password."
        )

    form = PolicySetPasswordForm(
        employee_user, request.POST if request.method == "POST" else None
    )
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(
            request,
            f"Password reset for {employee_user.username}. Provide the replacement password through the store's approved process.",
        )
        return redirect("employee_management")

    return render(
        request,
        "accounts/reset_employee_password.html",
        {"form": form, "employee_user": employee_user},
    )


# Confirm and perform account deletion while retaining employee business history.
# Inputs: request: General Manager GET/POST; user_id: target user key; POST needs the exact confirmation username.
# Output: Returns confirmation HTML or a redirect after mutation; locks administrators and rejects protected account removal.
@login_required
@general_manager_required
@require_http_methods(["GET", "POST"])
@transaction.atomic
def delete_employee_view(request, user_id):
    # Lock the administrator set and target before checking the last-admin rule.
    list(EmployeeProfile.objects.select_for_update().filter(role="gen_man"))
    target = get_object_or_404(User.objects.select_for_update(), pk=user_id)
    profile = target.employeeprofile
    if target == request.user or (
        target.is_superuser and not request.user.is_superuser
    ):
        raise PermissionDenied(
            "You cannot remove yourself or a higher-level administrator."
        )
    if (
        profile.is_general_manager
        and target.is_active
        and not EmployeeProfile.objects.filter(role="gen_man", user__is_active=True)
        .exclude(pk=profile.pk)
        .exists()
    ):
        raise PermissionDenied("Keep at least one active General Manager.")
    if (
        target.is_superuser
        and not User.objects.filter(is_superuser=True, is_active=True)
        .exclude(pk=target.pk)
        .exists()
    ):
        raise PermissionDenied("Keep at least one active superuser.")
    if request.method == "POST":
        if request.POST.get("confirmation") != target.username:
            messages.error(request, "Type the account's exact username to confirm.")
        else:
            profile.archived_name = profile.display_name
            profile.clock_employee_id = ""
            profile.clock_pin_hash = ""
            profile.save(
                update_fields=["archived_name", "clock_employee_id", "clock_pin_hash"]
            )
            target.delete()
            messages.success(
                request, "Account deleted. Scheduling and request history retained."
            )
            return redirect("employee_management")
    return render(
        request,
        "accounts/confirm_account_action.html",
        {
            "target": target,
            "draft_count": profile.scheduled_shifts.count(),
            "published_count": profile.published_shifts.count(),
            "request_count": profile.timeoffrequest_set.count(),
        },
    )
