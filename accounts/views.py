from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.shortcuts import get_object_or_404, redirect, render
from django.core.exceptions import PermissionDenied
from django.db import transaction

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
    employees = EmployeeProfile.objects.select_related("user").order_by("employee_id")
    return render(
        request,
        "accounts/employee_management.html",
        {"employees": employees},
    )


@login_required
@general_manager_required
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
def edit_employee_view(request, user_id):
    employee_user = get_object_or_404(User, pk=user_id)
    profile = employee_user.employeeprofile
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
