from datetime import datetime, timedelta
import json

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.db.models import Q
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_http_methods

from accounts.decorators import manager_required
from accounts.models import EmployeeProfile
from core.time_utils import clock_seconds
from availability.models import Availability
from timeoff.models import TimeOffRequest
from .forms import CoverageSlotForm, StaffingTemplateForm
from .models import (
    CoverageSlot,
    PublishedShift,
    ScheduledShift,
    WeeklySchedule,
    StaffingTemplateBlock,
)
from .services import (
    apply_staffing_template,
    coverage_report,
    generate_schedule,
    group_coverage_gaps,
    hours_report,
    mark_changed,
    publish_schedule,
)

DAY_ORDER = Availability.DAY_CHOICES
ROLE_GROUPS = [
    ("Managers", ["assistant_man", "gen_man"]),
    ("Insiders", ["insider", "shift_lead"]),
    ("Drivers", ["driver"]),
]


# Normalize a supplied calendar date to its Monday week start.
# Inputs: raw_value: optional YYYY-MM-DD string; missing values use the Django local date.
# Output: Returns datetime.date for Monday; raises ValueError for malformed dates.
def _start_of_week(raw_value=None):
    parsed = (
        datetime.strptime(raw_value, "%Y-%m-%d").date()
        if raw_value
        else timezone.localdate()
    )
    return parsed - timedelta(days=parsed.weekday())


# Parse editor clock text in the supported 24-hour or AM/PM formats.
# Inputs: value: time string; surrounding whitespace and periods in AM/PM are normalized.
# Output: Returns datetime.time or raises ValueError when no supported format matches.
def _parse_time_value(value):
    normalized = value.strip().lower().replace(".", "")
    for fmt in ("%H:%M", "%I:%M%p", "%I:%M %p"):
        try:
            return datetime.strptime(normalized, fmt).time()
        except ValueError:
            continue
    raise ValueError("Use a valid time with AM or PM.")


# Display the permitted published shifts for a selected week.
# Inputs: request: authenticated GET; optional week_start and scope=all; all-staff scope requires a manager profile.
# Output: Returns schedule HTML grouped by day, or redirects with an error for an invalid week.
@login_required
@require_http_methods(["GET"])
def employee_schedule_view(request):
    try:
        week = _start_of_week(request.GET.get("week_start"))
    except ValueError:
        messages.error(request, "Please choose a valid week.")
        return redirect("scheduling:employee")
    schedule = WeeklySchedule.objects.filter(week_start=week, published=True).first()
    shifts = (
        PublishedShift.objects.filter(schedule=schedule).select_related(
            "schedule", "employee__user"
        )
        if schedule
        else PublishedShift.objects.none()
    )
    all_staff = (
        request.user.employeeprofile.is_manager and request.GET.get("scope") == "all"
    )
    if not all_staff:
        shifts = shifts.filter(employee=request.user.employeeprofile)
    # Order visible published shifts by calendar date, start time, and employee identifier.
    # Inputs: Sort-key callback takes s: PublishedShift with schedule and employee loaded.
    # Output: Callback returns (shift_date, start_time, employee_id); the enclosing call produces the ordered display list.
    shifts = sorted(
        shifts, key=lambda s: (s.shift_date, s.start_time, s.employee.employee_id)
    )
    days = [
        {
            "date": week + timedelta(days=i),
            "label": label,
            "shifts": [s for s in shifts if s.day == key],
        }
        for i, (key, label) in enumerate(DAY_ORDER)
    ]
    return render(
        request,
        "scheduling/employee_schedule.html",
        {
            "schedule": schedule,
            "selected_week": week,
            "previous_week": week - timedelta(days=7),
            "next_week": week + timedelta(days=7),
            "shifts": shifts,
            "days": days,
            "all_staff": all_staff,
        },
    )


# Download a published week PDF within the requesting user visibility.
# Inputs: request: authenticated GET with optional week_start; managers receive the team, other employees only their own rows.
# Output: Returns a private PDF attachment; raises Http404 for an invalid or unpublished week.
@login_required
@require_http_methods(["GET"])
def published_schedule_pdf(request):
    try:
        week = _start_of_week(request.GET.get("week_start"))
    except ValueError:
        from django.http import Http404

        raise Http404("Invalid week")
    schedule = get_object_or_404(WeeklySchedule, week_start=week, published=True)
    # Exactly the same visibility as the posted HTML schedule.
    shifts = schedule.published_shifts.select_related("employee__user", "schedule")
    if request.user.employeeprofile.is_manager:
        employees = (
            EmployeeProfile.objects.filter(
                Q(user__is_active=True) | Q(published_shifts__schedule=schedule)
            )
            .select_related("user")
            .distinct()
        )
    else:
        shifts = shifts.filter(employee=request.user.employeeprofile)
        employees = [request.user.employeeprofile]
    from .pdf import build_schedule_pdf

    response = HttpResponse(
        build_schedule_pdf(schedule, list(shifts), employees),
        content_type="application/pdf",
    )
    response["Content-Disposition"] = f'attachment; filename="schedule-{week}.pdf"'
    response["Cache-Control"] = "private, no-store"
    return response


# Replace and validate the complete saved draft from editor JSON.
# Inputs: schedule: locked saved week; employees: allowed profiles; raw: JSON shift list, at most 2000 entries; requires an atomic caller.
# Output: Returns None; replaces shifts and advances revision; raises ValidationError so the caller rolls back all changes on failure.
def _save_shifts(schedule, employees, raw):
    try:
        data = json.loads(raw)
    except (ValueError, TypeError) as exc:
        raise ValidationError("Invalid shift data. Reload the builder.") from exc
    if not isinstance(data, list) or len(data) > 2000:
        raise ValidationError("Invalid shift list.")
    old = {s.pk: s for s in schedule.shifts.all()}
    allowed = {e.pk: e for e in employees}
    seen = set()
    saved_shifts = []
    # Atomic caller rolls this back in full if any replacement fails validation.
    schedule.shifts.all().delete()
    for entry in data:
        if not isinstance(entry, dict):
            raise ValidationError("Invalid shift entry.")
        try:
            employee = allowed[int(entry["employee"])]
            pk = entry.get("id")
            if pk is not None and (pk not in old or pk in seen):
                raise ValidationError("Unknown or duplicate shift ID.")
            seen.add(pk) if pk is not None else None
            prior = old.get(pk)
            start, end = _parse_time_value(entry["start"]), _parse_time_value(
                entry["end"]
            )
            position = entry["position"]
            manager_coverage = entry.get("manager_coverage", False)
            if not isinstance(manager_coverage, bool):
                raise ValidationError("Invalid manager coverage choice.")
            reason = entry.get("override_reason", "").strip()
            unchanged = prior and (
                prior.employee_id,
                prior.day,
                prior.start_time,
                prior.end_time,
                prior.position,
                prior.manager_coverage,
                prior.override_reason,
            ) == (
                employee.pk,
                entry["day"],
                start,
                end,
                position,
                manager_coverage,
                reason,
            )
            shift = ScheduledShift(
                pk=pk,
                schedule=schedule,
                employee=employee,
                day=entry["day"],
                start_time=start,
                end_time=end,
                position=position,
                manager_coverage=manager_coverage,
                override_reason=reason,
                source=prior.source if unchanged else "manual",
            )
            shift.save()
            saved_shifts.append(shift)
        except (KeyError, TypeError, AttributeError, ValueError) as exc:
            raise ValidationError(
                "Invalid shift data. Every shift needs an employee, day, position and valid times."
            ) from exc
    # Validate the complete final draft, including both sides of overlaps and
    # weekly totals. The caller rolls back every write if validation fails.
    for shift in saved_shifts:
        try:
            shift.full_clean()
        except ValidationError as exc:
            raise ValidationError(
                f"{shift.employee.display_name} · {shift.get_day_display()} {shift.start_time:%I:%M %p}–{shift.end_time:%I:%M %p}: {'; '.join(exc.messages)}"
            ) from exc
    mark_changed(schedule)


# Decode unsaved editor entries into minute-based display data.
# Inputs: raw: JSON shift list, at most 2000 entries; employees: allowed profiles; entries require known employee/day and parseable times.
# Output: Returns copied entry dictionaries with numeric start/end minutes; raises ValidationError on bad input; performs no writes.
def _preview_shifts(raw, employees):
    """Decode editor state without saving other days or validating conflicts."""
    try:
        candidate = json.loads(raw)
        if not isinstance(candidate, list) or len(candidate) > 2000:
            raise ValueError
        allowed = {employee.pk for employee in employees}
        converted = []
        for entry in candidate:
            if entry["employee"] not in allowed or entry["day"] not in dict(DAY_ORDER):
                raise ValueError
            converted.append(
                {
                    **entry,
                    "start": float(
                        clock_seconds(_parse_time_value(entry["start"])) / 60
                    ),
                    "end": float(
                        clock_seconds(_parse_time_value(entry["end"]), end=True) / 60
                    ),
                }
            )
        return converted
    except (ValueError, TypeError, KeyError, AttributeError) as exc:
        raise ValidationError(
            "Invalid preview data. The selected day was not cleared."
        ) from exc


# Render weekly drafts and process authorized builder, staffing, and publication actions.
# Inputs: request: manager GET/POST; selected week, revision, action, and action-specific fields; only General Managers may POST.
# Output: Returns builder HTML or a redirect with messages; mutations lock/check revisions and preserve valid previews after save errors.
@login_required
@manager_required
@require_http_methods(["GET", "POST"])
def schedule_builder_view(request):
    can_edit = request.user.employeeprofile.is_general_manager
    if request.method == "POST" and not can_edit:
        raise PermissionDenied(
            "Assistant Managers can view drafts but cannot change schedules."
        )
    try:
        week = _start_of_week(
            request.POST.get("week_start") or request.GET.get("week_start")
        )
    except ValueError:
        messages.error(request, "Please choose a valid week date.")
        return redirect("scheduling:builder")
    schedule = WeeklySchedule.objects.filter(week_start=week).first()
    employees = (
        list(
            EmployeeProfile.objects.filter(
                Q(user__is_active=True) | Q(scheduled_shifts__schedule=schedule)
            )
            .select_related("user")
            .distinct()
            .order_by("role", "employee_id")
        )
        if schedule
        else list(
            EmployeeProfile.objects.filter(user__is_active=True)
            .select_related("user")
            .order_by("role", "employee_id")
        )
    )
    coverage_form = CoverageSlotForm(
        schedule=schedule or WeeklySchedule(week_start=week), auto_id="coverage_%s"
    )
    template_form = StaffingTemplateForm(auto_id="template_%s")
    unsaved_entries = None
    if request.method == "POST":
        try:
            with transaction.atomic():
                schedule, _ = WeeklySchedule.objects.get_or_create(week_start=week)
                schedule = WeeklySchedule.objects.select_for_update().get(
                    pk=schedule.pk
                )
                if request.POST.get("revision") != str(schedule.revision):
                    raise ValidationError(
                        "This week changed in another session. Reload the week before saving."
                    )
                action = request.POST.get("action")
                if action == "save":
                    try:
                        _save_shifts(schedule, employees, request.POST.get("shifts"))
                    except ValidationError:
                        # Keep well-formed slider input on validation errors, but never
                        # restore an obsolete draft after a revision conflict.
                        try:
                            unsaved_entries = _preview_shifts(
                                request.POST.get("shifts", ""), employees
                            )
                        except ValidationError:
                            pass
                        raise
                    messages.success(
                        request, "Draft saved. Publish when ready to share."
                    )
                elif action == "clear_day":
                    day = request.POST.get("day")
                    if day not in dict(DAY_ORDER):
                        raise ValidationError("Choose a valid day to clear.")
                    if request.POST.get("preview_shifts"):
                        preview = _preview_shifts(
                            request.POST["preview_shifts"], employees
                        )
                        unsaved_entries = [
                            entry for entry in preview if entry["day"] != day
                        ]
                    count, _ = schedule.shifts.filter(day=day).delete()
                    mark_changed(schedule)
                    messages.success(
                        request,
                        f"{dict(DAY_ORDER)[day]} cleared: {count} saved draft shifts removed, along with any preview shifts for that day. Staffing requirements and published shifts retained.",
                    )
                elif action == "clear_schedule":
                    count, _ = schedule.shifts.all().delete()
                    mark_changed(schedule)
                    messages.success(
                        request,
                        f"Week of {week}: draft cleared. {count} saved shifts removed. Staffing requirements and published shifts retained.",
                    )
                elif action == "publish":
                    publish_schedule(schedule)
                    messages.success(
                        request,
                        "Schedule published. Employees can now see this version.",
                    )
                elif action == "generate":
                    if not schedule.coverage_slots.exists():
                        raise ValidationError(
                            "Apply the weekday template or add coverage before generating."
                        )
                    for warning in generate_schedule(schedule):
                        messages.warning(request, warning)
                    messages.success(
                        request,
                        "Draft generated. All existing shifts were preserved. Review unfilled coverage before publishing.",
                    )
                elif action == "template_apply":
                    apply_staffing_template(schedule)
                    messages.success(
                        request,
                        "Weekday template applied. Weekly requirements replaced; all shifts preserved.",
                    )
                elif action == "template_save":
                    block = (
                        get_object_or_404(
                            StaffingTemplateBlock.objects.select_for_update(),
                            pk=request.POST["block_id"],
                        )
                        if request.POST.get("block_id")
                        else None
                    )
                    template_form = StaffingTemplateForm(
                        request.POST, instance=block, auto_id="template_%s"
                    )
                    if not template_form.is_valid():
                        raise ValidationError(
                            [
                                f'{key}: {", ".join(value)}'
                                for key, value in template_form.errors.items()
                            ]
                        )
                    template_form.save()
                    mark_changed(schedule)
                    messages.success(
                        request,
                        "Reusable weekday block saved. Apply the template to update this week.",
                    )
                elif action == "template_delete":
                    get_object_or_404(
                        StaffingTemplateBlock, pk=request.POST.get("block_id")
                    ).delete()
                    mark_changed(schedule)
                    messages.success(
                        request,
                        "Template block removed. Existing weekly requirements and shifts retained.",
                    )
                elif action == "coverage_save":
                    slot = (
                        get_object_or_404(
                            CoverageSlot, pk=request.POST["slot_id"], schedule=schedule
                        )
                        if request.POST.get("slot_id")
                        else None
                    )
                    coverage_form = CoverageSlotForm(
                        request.POST,
                        schedule=schedule,
                        instance=slot,
                        auto_id="coverage_%s",
                    )
                    if not coverage_form.is_valid():
                        raise ValidationError(
                            [
                                f'{key}: {", ".join(value)}'
                                for key, value in coverage_form.errors.items()
                            ]
                        )
                    coverage_form.save()
                    mark_changed(schedule)
                    messages.success(request, "Coverage saved.")
                elif action == "coverage_delete":
                    get_object_or_404(
                        CoverageSlot, pk=request.POST.get("slot_id"), schedule=schedule
                    ).delete()
                    mark_changed(schedule)
                else:
                    raise ValidationError("Unknown schedule action.")
            if unsaved_entries is None:
                selected_day = (
                    f'&day={request.POST["day"]}' if action == "clear_day" else ""
                )
                return redirect(
                    f"{request.path}?week_start={week.isoformat()}{selected_day}"
                )
        except (ValidationError, ValueError) as exc:
            messages.error(
                request,
                (
                    "; ".join(exc.messages)
                    if isinstance(exc, ValidationError)
                    else str(exc)
                ),
            )
            schedule = WeeklySchedule.objects.filter(week_start=week).first()
    if (
        request.method == "GET"
        and request.GET.get("edit_slot")
        and schedule
        and can_edit
    ):
        coverage_form = CoverageSlotForm(
            schedule=schedule,
            instance=get_object_or_404(
                CoverageSlot, pk=request.GET["edit_slot"], schedule=schedule
            ),
            auto_id="coverage_%s",
        )
    if request.method == "GET" and request.GET.get("edit_block") and can_edit:
        template_form = StaffingTemplateForm(
            instance=get_object_or_404(
                StaffingTemplateBlock, pk=request.GET["edit_block"]
            ),
            auto_id="template_%s",
        )
    existing = (
        list(schedule.shifts.select_related("employee__user")) if schedule else []
    )
    availability = {
        (a.employee_id, a.day): a
        for a in Availability.objects.filter(employee__in=employees)
    }
    requests = list(
        TimeOffRequest.objects.filter(
            employee__in=employees,
            status__in=["pending", "approved"],
            date_requested__lte=week + timedelta(days=6),
        ).filter(
            Q(end_date__gte=week) | Q(end_date__isnull=True, date_requested__gte=week)
        )
    )
    editor_data = {
        "days": [
            {"key": key, "label": label, "date": str(week + timedelta(days=i))}
            for i, (key, label) in enumerate(DAY_ORDER)
        ],
        "employees": [],
        "shifts": [
            {
                "id": s.pk,
                "employee": s.employee_id,
                "day": s.day,
                "start": float(clock_seconds(s.start_time) / 60),
                "end": float(clock_seconds(s.end_time, end=True) / 60),
                "position": s.position,
                "manager_coverage": s.manager_coverage,
                "override_reason": s.override_reason,
            }
            for s in existing
        ],
    }
    editor_data["savedShifts"] = editor_data["shifts"]
    selected_day = (
        request.POST.get("day")
        if request.POST.get("action") == "clear_day"
        else request.GET.get("day")
    )
    editor_data["selectedDay"] = (
        selected_day if selected_day in dict(DAY_ORDER) else "monday"
    )
    if unsaved_entries == editor_data["savedShifts"]:
        unsaved_entries = None
    if unsaved_entries is not None and request.POST.get("action") == "clear_day":
        messages.info(
            request,
            "Unsaved edits on other days are retained in the preview. Save Draft to keep them.",
        )
    editor_data["unsaved"] = unsaved_entries is not None
    if unsaved_entries is not None:
        editor_data["shifts"] = unsaved_entries
    for employee in employees:
        availability_data = {}
        for day, _ in DAY_ORDER:
            item = availability.get((employee.pk, day))
            availability_data[day] = {
                "available": bool(
                    item
                    and item.is_available
                    and item.start_time is not None
                    and item.end_time is not None
                ),
                "start": (
                    float(clock_seconds(item.start_time) / 60)
                    if item and item.start_time is not None
                    else None
                ),
                "end": (
                    float(clock_seconds(item.end_time, end=True) / 60)
                    if item and item.end_time is not None
                    else None
                ),
            }
        editor_data["employees"].append(
            {
                "id": employee.pk,
                "name": employee.display_name,
                "role": employee.get_role_display(),
                "positions": employee.qualified_positions,
                "defaultPosition": employee.default_position,
                "manager": employee.is_manager,
                "active": bool(employee.user_id and employee.user.is_active),
                "requested": employee.requested_hours,
                "minimum": employee.minimum_hours,
                "target": employee.target_hours,
                "maximum": employee.maximum_hours,
                "availability": availability_data,
                "requests": [
                    {
                        "startDate": str(item.date_requested),
                        "endDate": str(item.end_date or item.date_requested),
                        "status": item.status,
                        "label": item.period_label,
                        "start": (
                            0
                            if item.full_day
                            else float(clock_seconds(item.start_time) / 60)
                        ),
                        "end": (
                            1440
                            if item.full_day
                            else float(clock_seconds(item.end_time, end=True) / 60)
                        ),
                    }
                    for item in requests
                    if item.employee_id == employee.pk
                ],
            }
        )
    template_blocks = list(StaffingTemplateBlock.objects.all())
    weekly_blocks = list(schedule.coverage_slots.all()) if schedule else []
    coverage_rows = coverage_report(schedule) if schedule else []
    hour_rows = hours_report(schedule)
    return render(
        request,
        "scheduling/builder.html",
        {
            "can_edit": can_edit,
            "editor_data": editor_data,
            "selected_week": week,
            "schedule": schedule,
            "revision": schedule.revision if schedule else 0,
            "day_order": DAY_ORDER,
            "draft_shifts": existing,
            "coverage_form": coverage_form,
            "template_form": template_form,
            "template_blocks": template_blocks,
            "weekly_blocks": weekly_blocks,
            "coverage_rows": coverage_rows,
            "coverage_gaps": group_coverage_gaps(coverage_rows),
            "hour_rows": hour_rows,
            "below_target_count": sum(row["below_target"] for row in hour_rows),
            "over_maximum_count": sum(
                row["hours"] > row["employee"].maximum_hours for row in hour_rows
            ),
            "template_open": bool(template_form.instance.pk or template_form.is_bound),
            "requirements_open": bool(
                coverage_form.instance.pk or coverage_form.is_bound
            ),
        },
    )
