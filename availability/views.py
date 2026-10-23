from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import render, redirect
from django.db import transaction

from accounts.decorators import manager_required
from accounts.models import EmployeeProfile

from .forms import AvailabilityForm
from .models import Availability


def _availability_days():
    return [
        "monday",
        "tuesday",
        "wednesday",
        "thursday",
        "friday",
        "saturday",
        "sunday",
    ]


@login_required
def availability_view(request):
    profile = request.user.employeeprofile
    availability_records = []

    for day in _availability_days():
        availability = Availability.objects.filter(employee=profile, day=day).first()
        if availability is None:
            availability = Availability(employee=profile, day=day, is_available=False)
        availability_records.append(availability)

    forms = []
    has_errors = False

    if request.method == "POST":
        for availability in availability_records:
            form = AvailabilityForm(request.POST, instance=availability, prefix=availability.day)
            forms.append(form)
            if not form.is_valid():
                has_errors = True

        if not has_errors:
            with transaction.atomic():
                for form in forms:
                    form.save()
            messages.success(request, "Availability updated successfully.")
            return redirect("availability:edit")

    if request.method != "POST":
        forms = [
            AvailabilityForm(instance=availability, prefix=availability.day)
            for availability in availability_records
        ]

    day_forms = zip(_availability_days(), forms)
    return render(request, "availability/availability.html", {"day_forms": day_forms})


@login_required
@manager_required
def availability_overview_view(request):
    employees = EmployeeProfile.objects.filter(user__is_active=True).select_related("user").prefetch_related("availability_set")
    options = [("all", "All Employees"), ("driver", "Driver"), ("insider", "Insider"), ("shift_lead", "Shift Lead"), ("manager", "Manager")]
    options += [(key, label) for key, label in EmployeeProfile.ROLE_CHOICES if key not in {"driver", "insider", "shift_lead", *EmployeeProfile.MANAGER_ROLES}]
    selected = request.GET.get("employee_type", "all")
    if selected not in dict(options):
        selected = "all"
    if selected == "manager":
        employees = employees.filter(role__in=EmployeeProfile.MANAGER_ROLES)
    elif selected != "all":
        employees = employees.filter(role=selected)
    rows = []
    for employee in employees:
        days = {item.day: item for item in employee.availability_set.all()}
        rows.append(
            {
                "employee": employee,
                "day_values": [days.get(day) for day in _availability_days()],
            }
        )

    return render(request, "availability/overview.html", {"rows": rows, "day_order": _availability_days(), "filter_options": options, "selected_type": selected})
