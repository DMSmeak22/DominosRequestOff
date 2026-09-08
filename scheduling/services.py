from collections import Counter
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from accounts.models import EmployeeProfile
from core.time_utils import format_clock, interval_contains
from .models import DAY_INDEX, ScheduledShift, PublishedShift, WeeklySchedule


def mark_changed(schedule):
    schedule.revision += 1
    schedule.save(update_fields=["revision", "updated_at"])


def _covering_shifts(schedule, slot):
    shifts = schedule.shifts.filter(
        employee__user__is_active=True, employee__role__in=slot.roles, day=slot.day,
    ).select_related("employee__user")
    return [shift for shift in shifts if interval_contains(
        shift.start_time, shift.end_time, slot.start_time, slot.end_time,
    )]


def coverage_report(schedule):
    rows = []
    for slot in schedule.coverage_slots.all():
        assigned = _covering_shifts(schedule, slot)
        count = len({s.employee_id for s in assigned if not s.hard_conflict_messages})
        rows.append({"slot": slot, "filled": count, "missing": max(0, slot.required_count - count), "assigned": assigned})
    return rows


def hours_report(schedule):
    rows = []
    for employee in EmployeeProfile.objects.filter(user__is_active=True).select_related("user").order_by("employee_id"):
        total = sum((s.hours for s in schedule.shifts.filter(employee=employee)), Decimal(0))
        rows.append({"employee": employee, "hours": total, "below_minimum": total < employee.minimum_hours, "below_target": total < employee.target_hours, "below_requested": total < employee.requested_hours})
    return rows


@transaction.atomic
def publish_schedule(schedule):
    schedule = WeeklySchedule.objects.select_for_update().get(pk=schedule.pk)
    shifts = list(schedule.shifts.select_related("employee__user"))
    for shift in shifts:
        shift.full_clean()
    schedule.published_shifts.all().delete()
    PublishedShift.objects.bulk_create([
        PublishedShift(schedule=schedule, employee=s.employee, day=s.day, start_time=s.start_time, end_time=s.end_time, role=s.employee.role)
        for s in shifts
    ])
    schedule.published = True
    schedule.published_at = timezone.now()
    schedule.published_revision = schedule.revision
    schedule.save(update_fields=["published", "published_at", "published_revision"])
    return schedule


def _candidate(slot, employee):
    shift = ScheduledShift(schedule=slot.schedule, employee=employee, day=slot.day, start_time=slot.start_time, end_time=slot.end_time, source="generated")
    try:
        shift.full_clean()
        return shift, []
    except ValidationError as exc:
        return None, exc.messages


@transaction.atomic
def generate_schedule(schedule):
    """Deterministic heuristic; rebuild generated shifts, preserve all manual shifts."""
    schedule = WeeklySchedule.objects.select_for_update().get(pk=schedule.pk)
    schedule.shifts.filter(source="generated").delete()
    employees = list(EmployeeProfile.objects.filter(user__is_active=True).select_related("user").order_by("employee_id"))
    slots = list(schedule.coverage_slots.all())

    def eligible_count(slot):
        return sum(_candidate(slot, e)[0] is not None for e in employees if e.role in slot.roles)

    slots.sort(key=lambda slot: (eligible_count(slot), DAY_INDEX[slot.day], slot.start_time, slot.role, slot.pk))
    warnings = []
    for shift in schedule.shifts.select_related("employee__user"):
        if shift.hard_conflict_messages:
            warnings.append(f"Saved manual shift for {shift.employee.display_name} on {shift.shift_date} needs correction: {'; '.join(shift.hard_conflict_messages)}")
    for slot in slots:
        assigned = {shift.employee_id for shift in _covering_shifts(schedule, slot) if not shift.hard_conflict_messages}
        while len(assigned) < slot.required_count:
            candidates = []
            reasons = Counter()
            for employee in employees:
                if employee.role not in slot.roles or employee.pk in assigned:
                    continue
                shift, errors = _candidate(slot, employee)
                if errors:
                    reasons.update(errors)
                    continue
                existing = list(schedule.shifts.filter(employee=employee))
                hours = sum((s.hours for s in existing), Decimal(0))
                rank = (hours >= employee.minimum_hours, hours >= employee.target_hours, hours >= employee.requested_hours, len(existing), hours, employee.employee_id)
                candidates.append((rank, shift))
            if not candidates:
                explanation = "; ".join(f"{reason} ({count})" for reason, count in sorted(reasons.items())) or "No additional active employees match this role."
                warnings.append(f"{slot.shift_date} {format_clock(slot.start_time)}–{format_clock(slot.end_time, end=True)} {slot.get_role_display()}: {slot.required_count - len(assigned)} unfilled. {explanation}")
                break
            candidates.sort(key=lambda item: item[0])
            chosen = candidates[0][1]
            chosen.save()
            assigned.add(chosen.employee_id)
    mark_changed(schedule)
    return warnings
