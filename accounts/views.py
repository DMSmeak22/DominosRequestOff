from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.shortcuts import get_object_or_404, redirect, render
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.views.decorators.http import require_http_methods
from django.views.decorators.debug import sensitive_post_parameters

from .decorators import general_manager_required, manager_required
from .forms import (
    EmployeeAccountCreationForm,
    EmployeeAccountUpdateForm,
    EmployeeProfileForm,
)
from .models import EmployeeProfile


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


@login_required
@manager_required
def employee_management_view(request):
    employees = EmployeeProfile.objects.filter(user__isnull=False).select_related("user").order_by("user__username")
    return render(
        request,
        "accounts/employee_management.html",
        {"employees": employees},
    )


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
    if not request.user.employeeprofile.is_general_manager and (profile.is_manager or employee_user.is_staff or employee_user.is_superuser):
        raise PermissionDenied

    if request.method == "POST":
        form = EmployeeAccountUpdateForm(request.POST, instance=profile, actor=request.user)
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


@login_required
@general_manager_required
@require_http_methods(["GET", "POST"])
@transaction.atomic
def account_action_view(request, user_id, action):
    if action not in {"delete", "deactivate"}:
        raise PermissionDenied
    # Lock the administrator set and target before checking the last-admin rule.
    list(EmployeeProfile.objects.select_for_update().filter(role="gen_man"))
    target = get_object_or_404(User.objects.select_for_update(), pk=user_id)
    profile = target.employeeprofile
    if target == request.user or (target.is_superuser and not request.user.is_superuser):
        raise PermissionDenied("You cannot remove yourself or a higher-level administrator.")
    if profile.is_general_manager and target.is_active and not EmployeeProfile.objects.filter(role="gen_man", user__is_active=True).exclude(pk=profile.pk).exists():
        raise PermissionDenied("Keep at least one active General Manager.")
    if target.is_superuser and not User.objects.filter(is_superuser=True, is_active=True).exclude(pk=target.pk).exists():
        raise PermissionDenied("Keep at least one active superuser.")
    if request.method == "POST":
        if request.POST.get("confirmation") != target.username:
            messages.error(request, "Type the account's exact username to confirm.")
        else:
            if action == "delete":
                profile.archived_name = profile.display_name
                profile.clock_employee_id = ""
                profile.clock_pin_hash = ""
                profile.save(update_fields=["archived_name", "clock_employee_id", "clock_pin_hash"])
                target.delete()
            else:
                target.is_active = False
                target.save(update_fields=["is_active"])
            messages.success(request, f"Account {'deleted' if action == 'delete' else 'deactivated'}. Scheduling and request history retained.")
            return redirect("employee_management")
    return render(request, "accounts/confirm_account_action.html", {"target": target, "action": action, "draft_count": profile.scheduled_shifts.count(), "published_count": profile.published_shifts.count(), "request_count": profile.timeoffrequest_set.count()})
