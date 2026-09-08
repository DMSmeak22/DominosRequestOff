from datetime import datetime, timedelta

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_http_methods

from accounts.decorators import general_manager_required
from accounts.models import EmployeeProfile
from core.time_utils import clock_seconds, format_clock
from availability.models import Availability
from timeoff.models import TimeOffRequest
from .forms import CoverageSlotForm
from .models import DAY_INDEX, CoverageSlot, PublishedShift, ScheduledShift, WeeklySchedule
from .services import coverage_report, generate_schedule, hours_report, mark_changed, publish_schedule

DAY_ORDER = Availability.DAY_CHOICES
ROLE_GROUPS = [("Insiders", ["insider"]), ("Drivers", ["driver"]), ("Managers", ["assistant_man", "gen_man"])]


def _start_of_week(raw_value=None):
    parsed = datetime.strptime(raw_value, "%Y-%m-%d").date() if raw_value else timezone.localdate()
    return parsed - timedelta(days=parsed.weekday())


def _parse_time_value(value):
    normalized = value.strip().lower().replace(".", "")
    for fmt in ("%H:%M", "%I:%M%p", "%I:%M %p"):
        try:
            return datetime.strptime(normalized, fmt).time()
        except ValueError:
            continue
    raise ValueError("Use times like 9:30 AM-5:00 PM. Include AM or PM for each time.")


def _parse_shift_range(value):
    parts = value.lower().replace(" to ", "-").split("-")
    if len(parts) != 2:
        raise ValueError("Enter shifts like 9:30 AM-5:00 PM. Separate multiple shifts with a semicolon.")
    return _parse_time_value(parts[0]), _parse_time_value(parts[1])


@login_required
@require_http_methods(["GET"])
def employee_schedule_view(request):
    try:
        week = _start_of_week(request.GET.get("week_start"))
    except ValueError:
        messages.error(request, "Please choose a valid week.")
        return redirect("scheduling:employee")
    schedule = WeeklySchedule.objects.filter(week_start=week, published=True).first()
    shifts = PublishedShift.objects.filter(schedule=schedule).select_related("schedule", "employee__user") if schedule else PublishedShift.objects.none()
    all_staff = request.user.employeeprofile.is_manager and request.GET.get("scope") == "all"
    if not all_staff:
        shifts = shifts.filter(employee=request.user.employeeprofile)
    shifts = sorted(shifts, key=lambda shift: (shift.shift_date, shift.start_time, shift.employee.employee_id))
    days = [{"date": week + timedelta(days=index), "label": label, "shifts": [s for s in shifts if s.day == key]} for index, (key, label) in enumerate(DAY_ORDER)]
    return render(request, "scheduling/employee_schedule.html", {"schedule": schedule, "selected_week": week, "previous_week": week - timedelta(days=7), "next_week": week + timedelta(days=7), "shifts": shifts, "days": days, "all_staff": all_staff})


def _save_grid(schedule, employees, data):
    old = list(schedule.shifts.all())
    schedule.shifts.all().delete()
    for employee in employees:
        for day, _ in DAY_ORDER:
            field = f"shift_{employee.pk}_{day}"
            value = data.get(field, "").strip()
            reason = data.get(f"override_{employee.pk}_{day}", "").strip()
            for entry in value.split(";"):
                if not entry.strip():
                    continue
                try:
                    start, end = _parse_shift_range(entry)
                    prior = next((s for s in old if s.employee_id == employee.pk and s.day == day and s.start_time == start and s.end_time == end and s.override_reason == reason), None)
                    shift = ScheduledShift(schedule=schedule, employee=employee, day=day, start_time=start, end_time=end, override_reason=reason, source=prior.source if prior else "manual")
                    shift.full_clean()
                    shift.save()
                except (ValueError, ValidationError) as exc:
                    detail = "; ".join(exc.messages) if isinstance(exc, ValidationError) else str(exc)
                    raise ValidationError(f"{employee.display_name}, {day.title()}: {detail}") from exc
    mark_changed(schedule)


@login_required
@general_manager_required
@require_http_methods(["GET", "POST"])
def schedule_builder_view(request):
    try:
        week = _start_of_week(request.POST.get("week_start") or request.GET.get("week_start"))
    except ValueError:
        messages.error(request, "Please choose a valid week date.")
        return redirect("scheduling:builder")
    schedule = WeeklySchedule.objects.filter(week_start=week).first()
    employees = list(EmployeeProfile.objects.filter(Q(user__is_active=True) | Q(scheduled_shifts__schedule=schedule)).select_related("user").distinct().order_by("role", "employee_id")) if schedule else list(EmployeeProfile.objects.filter(user__is_active=True).select_related("user").order_by("role", "employee_id"))
    coverage_form = CoverageSlotForm(schedule=schedule or WeeklySchedule(week_start=week))
    preserve_grid = False
    if request.method == "POST":
        action = request.POST.get("action", "save")
        try:
            with transaction.atomic():
                schedule, _ = WeeklySchedule.objects.get_or_create(week_start=week)
                schedule = WeeklySchedule.objects.select_for_update().get(pk=schedule.pk)
                if request.POST.get("revision") != str(schedule.revision):
                    raise ValidationError("This week changed in another session. Reload the week before saving.")
                if action == "save":
                    preserve_grid = True
                    _save_grid(schedule, employees, request.POST)
                    messages.success(request, "Draft saved. Publish when ready to share.")
                elif action == "publish":
                    publish_schedule(schedule)
                    messages.success(request, "Schedule published. Employees can now see this version.")
                elif action == "generate":
                    if not schedule.coverage_slots.exists():
                        raise ValidationError("Add at least one coverage slot before generating.")
                    warnings = generate_schedule(schedule)
                    for warning in warnings:
                        messages.warning(request, warning)
                    messages.success(request, "Draft generated. Manual shifts were preserved. Review coverage and hours before publishing.")
                elif action == "coverage_save":
                    slot = get_object_or_404(CoverageSlot, pk=request.POST["slot_id"], schedule=schedule) if request.POST.get("slot_id") else None
                    coverage_form = CoverageSlotForm(request.POST, schedule=schedule, instance=slot)
                    if not coverage_form.is_valid():
                        raise ValidationError([f"{key}: {', '.join(value)}" for key, value in coverage_form.errors.items()])
                    coverage_form.save()
                    mark_changed(schedule)
                    messages.success(request, "Coverage saved.")
                elif action == "coverage_delete":
                    get_object_or_404(CoverageSlot, pk=request.POST.get("slot_id"), schedule=schedule).delete()
                    mark_changed(schedule)
                    messages.success(request, "Coverage removed. Regenerate if generated shifts need updating.")
                else:
                    raise ValidationError("Unknown schedule action.")
            return redirect(f"{request.path}?week_start={week.isoformat()}")
        except (ValidationError, ValueError) as exc:
            messages.error(request, "; ".join(exc.messages) if isinstance(exc, ValidationError) else str(exc))
            schedule = WeeklySchedule.objects.filter(week_start=week).first()
    if request.method == "GET" and request.GET.get("edit_slot") and schedule:
        slot = get_object_or_404(CoverageSlot, pk=request.GET["edit_slot"], schedule=schedule)
        coverage_form = CoverageSlotForm(schedule=schedule, instance=slot)
    existing = list(schedule.shifts.select_related("employee__user")) if schedule else []
    availability_by_cell = {(a.employee_id, a.day): a for a in Availability.objects.filter(employee__in=employees)}
    week_requests = list(TimeOffRequest.objects.filter(
        employee__in=employees, status__in=["pending", "approved"], date_requested__lte=week + timedelta(days=6),
    ).filter(Q(end_date__gte=week) | Q(end_date__isnull=True, date_requested__gte=week)))
    grouped_rows = []
    for label, roles in ROLE_GROUPS:
        rows = []
        for employee in employees:
            if employee.role not in roles:
                continue
            cells = []
            for day, day_label in DAY_ORDER:
                shifts = [s for s in existing if s.employee_id == employee.pk and s.day == day]
                field = f"shift_{employee.pk}_{day}"
                override_field = f"override_{employee.pk}_{day}"
                issues = [issue for shift in shifts for issue in shift.issue_messages]
                availability = availability_by_cell.get((employee.pk, day))
                if not availability or not availability.is_available:
                    issues.append("Unavailable")
                current_date = week + timedelta(days=DAY_INDEX[day])
                for item in week_requests:
                    if item.employee_id == employee.pk and item.status == "approved" and item.date_requested <= current_date <= (item.end_date or item.date_requested):
                        issues.append(f"Approved request off: {item.period_label}")
                cells.append({"field_name": field, "override_field": override_field, "day_label": day_label, "value": request.POST.get(field, "") if preserve_grid else "; ".join(f"{format_clock(s.start_time)}-{format_clock(s.end_time)}" for s in shifts), "override": request.POST.get(override_field, "") if preserve_grid else next((s.override_reason for s in shifts if s.override_reason), ""), "issues": list(dict.fromkeys(issues)), "availability": availability})
            rows.append({"employee": employee, "cells": cells})
        grouped_rows.append({"label": label, "rows": rows})
    editor_data = {
        "days": [{"key": key, "label": label, "date": str(week + timedelta(days=index))} for index, (key, label) in enumerate(DAY_ORDER)],
        "unsaved": preserve_grid,
        "employees": [],
    }
    for employee in employees:
        availability_data = {}
        for day, _ in DAY_ORDER:
            item = availability_by_cell.get((employee.pk, day))
            availability_data[day] = {
                "available": bool(item and item.is_available and item.start_time is not None and item.end_time is not None),
                "start": float(clock_seconds(item.start_time) / 60) if item and item.start_time is not None else None,
                "end": float(clock_seconds(item.end_time, end=True) / 60) if item and item.end_time is not None else None,
            }
        editor_data["employees"].append({
            "id": employee.pk, "name": employee.display_name, "role": employee.get_role_display(),
            "active": employee.user.is_active, "requested": employee.requested_hours,
            "minimum": employee.minimum_hours, "target": employee.target_hours, "maximum": employee.maximum_hours,
            "availability": availability_data,
            "requests": [{"startDate": str(item.date_requested), "endDate": str(item.end_date or item.date_requested),
                          "status": item.status, "label": item.period_label, "reason": item.reason,
                          "start": 0 if item.full_day else float(clock_seconds(item.start_time) / 60),
                          "end": 1440 if item.full_day else float(clock_seconds(item.end_time, end=True) / 60)}
                         for item in week_requests if item.employee_id == employee.pk],
        })
    return render(request, "scheduling/builder.html", {"editor_data": editor_data, "selected_week": week, "schedule": schedule, "revision": schedule.revision if schedule else 0, "day_order": DAY_ORDER, "grouped_rows": grouped_rows, "coverage_form": coverage_form, "coverage_rows": coverage_report(schedule) if schedule else [], "hour_rows": hours_report(schedule) if schedule else []})
