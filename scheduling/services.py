from collections import Counter
from datetime import time
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from accounts.models import EmployeeProfile
from core.time_utils import clock_seconds, format_clock, interval_contains, valid_interval
from .models import DAY_INDEX, CoverageSlot, ScheduledShift, PublishedShift, WeeklySchedule, StaffingTemplateBlock


def mark_changed(schedule):
    schedule.revision += 1
    schedule.save(update_fields=["revision", "updated_at"])


def _covering_shifts(schedule, slot):
    shifts = schedule.shifts.filter(
        employee__user__is_active=True, employee__role__in=slot.roles, day=slot.day,
    ).select_related("employee__user")
    return [shift for shift in shifts if (shift.manager_coverage if slot.role == "manager" else not shift.manager_coverage and shift.position == slot.role) and interval_contains(
        shift.start_time, shift.end_time, slot.start_time, slot.end_time,
    )]


def coverage_segments(schedule):
    """Sweep all block boundaries; overlapping blocks add their required counts."""
    blocks = list(schedule.coverage_slots.all())
    shifts = list(schedule.shifts.all())
    result = [b for b in blocks if not valid_interval(b.start_time, b.end_time)]
    blocks = [b for b in blocks if valid_interval(b.start_time, b.end_time)]
    def as_time(seconds):
        seconds = int(seconds) % 86400
        return time(seconds // 3600, seconds % 3600 // 60, seconds % 60)
    for day in DAY_INDEX:
        day_blocks = [b for b in blocks if b.day == day]
        points = sorted({clock_seconds(t, end=end) for b in day_blocks + [s for s in shifts if s.day == day] for t, end in [(b.start_time, False), (b.end_time, True)]})
        for start, end in zip(points, points[1:]):
            needs = Counter()
            for block in day_blocks:
                if clock_seconds(block.start_time) <= start and clock_seconds(block.end_time, end=True) >= end:
                    needs[block.role] += block.required_count
            for role, count in sorted(needs.items()):
                result.append(CoverageSlot(schedule=schedule, day=day, start_time=as_time(start), end_time=as_time(end), role=role, required_count=count))
    return result


@transaction.atomic
def apply_staffing_template(schedule):
    schedule = WeeklySchedule.objects.select_for_update().get(pk=schedule.pk)
    blocks = list(StaffingTemplateBlock.objects.all())
    if not blocks:
        raise ValidationError("Add weekday staffing blocks before applying the template.")
    # Explicit UI action replaces requirements only; scheduled work is untouched.
    schedule.coverage_slots.all().delete()
    CoverageSlot.objects.bulk_create([CoverageSlot(schedule=schedule, day=b.day, start_time=b.start_time, end_time=b.end_time, role=b.role, required_count=b.required_count) for b in blocks])
    mark_changed(schedule)


def coverage_report(schedule):
    rows = []
    for slot in coverage_segments(schedule):
        assigned = _covering_shifts(schedule, slot)
        count = len({s.employee_id for s in assigned if not s.hard_conflict_messages})
        rows.append({"slot": slot, "filled": count, "missing": max(0, slot.required_count - count), "assigned": assigned})
    return rows


def hours_report(schedule):
    rows = []
    employees = EmployeeProfile.objects.filter(Q(user__is_active=True) | Q(scheduled_shifts__schedule=schedule)).distinct() if schedule else EmployeeProfile.objects.filter(user__is_active=True)
    for employee in employees.select_related("user").order_by("employee_id"):
        total = sum((s.hours for s in schedule.shifts.filter(employee=employee)), Decimal(0)) if schedule else Decimal(0)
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
        PublishedShift(schedule=schedule, employee=s.employee, day=s.day, start_time=s.start_time, end_time=s.end_time, role=s.employee.role, position=s.position, manager_coverage=s.manager_coverage)
        for s in shifts
    ])
    schedule.published = True
    schedule.published_at = timezone.now()
    schedule.published_revision = schedule.revision
    schedule.save(update_fields=["published", "published_at", "published_revision"])
    return schedule


def _candidate(slot, employee):
    shift = ScheduledShift(schedule=slot.schedule, employee=employee, day=slot.day, start_time=slot.start_time, end_time=slot.end_time, source="generated", position="shift_lead" if slot.role == "manager" else slot.role, manager_coverage=slot.role == "manager")
    try:
        shift.full_clean()
        return shift, []
    except ValidationError as exc:
        return None, exc.messages


@transaction.atomic
def generate_schedule(schedule):
    """Deterministic heuristic; fill additive shortages without replacing saved work."""
    schedule = WeeklySchedule.objects.select_for_update().get(pk=schedule.pk)
    employees = list(EmployeeProfile.objects.filter(user__is_active=True).select_related("user").order_by("employee_id"))
    slots = coverage_segments(schedule)

    def eligible_count(slot):
        return sum(_candidate(slot, e)[0] is not None for e in employees if e.role in slot.roles)

    slots.sort(key=lambda slot: (eligible_count(slot), DAY_INDEX[slot.day], slot.start_time, slot.role))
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
