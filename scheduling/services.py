# Copyright © 2026 Dylan Smeak. See LICENSE.txt for permitted use.
from collections import Counter
from datetime import time
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from accounts.models import EmployeeProfile
from core.time_utils import (
    clock_seconds,
    duration_hours,
    format_clock,
    interval_contains,
    valid_interval,
)
from .models import (
    DAY_INDEX,
    CoverageSlot,
    ScheduledShift,
    PublishedShift,
    WeeklySchedule,
    StaffingTemplateBlock,
)


# Advance the saved draft revision after a schedule mutation.
# Inputs: schedule: persisted WeeklySchedule with its current revision; caller provides any needed transaction/lock.
# Output: Returns None; increments revision in memory and saves revision and updated_at.
def mark_changed(schedule):
    schedule.revision += 1
    schedule.save(update_fields=["revision", "updated_at"])


# Find active, qualified shifts that span a staffing requirement.
# Inputs: schedule: saved WeeklySchedule; slot: CoverageSlot with day, role, and valid time boundaries.
# Output: Returns a list of covering shifts with matching position/manager category; conflict filtering is left to callers.
def _covering_shifts(schedule, slot):
    shifts = schedule.shifts.filter(
        employee__user__is_active=True,
        day=slot.day,
    ).select_related("employee__user")
    return [
        shift
        for shift in shifts
        if slot.can_be_covered_by(shift.employee)
        and (
            shift.manager_coverage
            if slot.role == "manager"
            else not shift.manager_coverage and shift.position == slot.role
        )
        and interval_contains(
            shift.start_time,
            shift.end_time,
            slot.start_time,
            slot.end_time,
        )
    ]


# Split staffing demand at all block and shift boundaries, adding overlapping needs.
# Inputs: schedule: saved WeeklySchedule with coverage_slots and shifts relations.
# Output: Returns CoverageSlot objects for each demanded segment plus original invalid blocks; generated segments are unsaved.
def coverage_segments(schedule):
    """Sweep all block boundaries; overlapping blocks add their required counts."""
    blocks = list(schedule.coverage_slots.all())
    shifts = list(schedule.shifts.all())
    result = [b for b in blocks if not valid_interval(b.start_time, b.end_time)]
    blocks = [b for b in blocks if valid_interval(b.start_time, b.end_time)]

    # Convert a segment boundary in seconds back into a stored clock time.
    # Inputs: seconds: numeric seconds since day start, including 86400 for the day-end boundary.
    # Output: Returns datetime.time after integer conversion and wrapping midnight to 00:00.
    def as_time(seconds):
        seconds = int(seconds) % 86400
        return time(seconds // 3600, seconds % 3600 // 60, seconds % 60)

    for day in DAY_INDEX:
        day_blocks = [b for b in blocks if b.day == day]
        points = sorted(
            {
                clock_seconds(t, end=end)
                for b in day_blocks + [s for s in shifts if s.day == day]
                for t, end in [(b.start_time, False), (b.end_time, True)]
            }
        )
        for start, end in zip(points, points[1:]):
            needs = Counter()
            for block in day_blocks:
                if (
                    clock_seconds(block.start_time) <= start
                    and clock_seconds(block.end_time, end=True) >= end
                ):
                    needs[block.role] += block.required_count
            for role, count in sorted(needs.items()):
                result.append(
                    CoverageSlot(
                        schedule=schedule,
                        day=day,
                        start_time=as_time(start),
                        end_time=as_time(end),
                        role=role,
                        required_count=count,
                    )
                )
    return result


# Replace one week staffing requirements from the reusable template atomically.
# Inputs: schedule: persisted WeeklySchedule; requires at least one StaffingTemplateBlock and a database row lock.
# Output: Returns None; replaces coverage slots and advances revision; raises ValidationError for an empty template.
@transaction.atomic
def apply_staffing_template(schedule):
    schedule = WeeklySchedule.objects.select_for_update().get(pk=schedule.pk)
    blocks = list(StaffingTemplateBlock.objects.all())
    if not blocks:
        raise ValidationError(
            "Add weekday staffing blocks before applying the template."
        )
    # Explicit UI action replaces requirements only; scheduled work is untouched.
    schedule.coverage_slots.all().delete()
    CoverageSlot.objects.bulk_create(
        [
            CoverageSlot(
                schedule=schedule,
                day=b.day,
                start_time=b.start_time,
                end_time=b.end_time,
                role=b.role,
                required_count=b.required_count,
            )
            for b in blocks
        ]
    )
    mark_changed(schedule)


# Count distinct conflict-free employees against each staffing-demand segment.
# Inputs: schedule: saved WeeklySchedule with requirements, shifts, and employee validation data.
# Output: Returns dictionaries with slot, filled, missing, and assigned; assigned also includes covering shifts with conflicts.
def coverage_report(schedule):
    rows = []
    for slot in coverage_segments(schedule):
        assigned = _covering_shifts(schedule, slot)
        count = len({s.employee_id for s in assigned if not s.hard_conflict_messages})
        rows.append(
            {
                "slot": slot,
                "filled": count,
                "missing": max(0, slot.required_count - count),
                "assigned": assigned,
            }
        )
    return rows


# Group adjacent shortages without changing the detailed coverage calculations.
# Inputs: rows: coverage_report dictionaries; days, positions, and missing counts define separate shortages.
# Output: Returns chronological gap dictionaries with their original segment rows; input rows and slots are unchanged.
def group_coverage_gaps(rows):
    gaps = []
    shortages = sorted(
        (row for row in rows if row["missing"]),
        # Sort shortage segments so adjacent periods of the same day/category can be grouped.
        # Inputs: Sort-key callback takes row: coverage-report dictionary with a slot; uses DAY_INDEX and clock_seconds.
        # Output: Returns a tuple of weekday index, coverage role, and start seconds for the surrounding sorted call.
        key=lambda row: (
            DAY_INDEX[row["slot"].day],
            row["slot"].role,
            clock_seconds(row["slot"].start_time),
        ),
    )
    for row in shortages:
        slot = row["slot"]
        previous = gaps[-1] if gaps else None
        if (
            previous
            and previous["slot"].day == slot.day
            and previous["slot"].role == slot.role
            and previous["missing"] == row["missing"]
            and valid_interval(previous["start_time"], previous["end_time"])
            and valid_interval(slot.start_time, slot.end_time)
            and clock_seconds(previous["end_time"], end=True)
            == clock_seconds(slot.start_time)
        ):
            previous["end_time"] = slot.end_time
            previous["segments"].append(row)
        else:
            gaps.append(
                {
                    "slot": slot,
                    "start_time": slot.start_time,
                    "end_time": slot.end_time,
                    "missing": row["missing"],
                    "segments": [row],
                }
            )
    # Return grouped shortages in chronological order with category tie-breaking.
    # Inputs: Sort-key callback takes gap: grouped shortage dictionary with slot and start_time.
    # Output: Callback returns weekday/start-seconds/role; the enclosing call returns the sorted gap list.
    return sorted(
        gaps,
        key=lambda gap: (
            DAY_INDEX[gap["slot"].day],
            clock_seconds(gap["start_time"]),
            gap["slot"].role,
        ),
    )


# Summarize weekly draft hours against employee goals.
# Inputs: schedule: WeeklySchedule or None; reads active employees and employees assigned to the selected schedule.
# Output: Returns employee/hours dictionaries with below_minimum, below_target, and below_requested flags; None yields zero totals.
def hours_report(schedule):
    rows = []
    employees = (
        EmployeeProfile.objects.filter(
            Q(user__is_active=True) | Q(scheduled_shifts__schedule=schedule)
        ).distinct()
        if schedule
        else EmployeeProfile.objects.filter(user__is_active=True)
    )
    for employee in employees.select_related("user").order_by("employee_id"):
        total = (
            sum(
                (s.hours for s in schedule.shifts.filter(employee=employee)), Decimal(0)
            )
            if schedule
            else Decimal(0)
        )
        rows.append(
            {
                "employee": employee,
                "hours": total,
                "below_minimum": total < employee.minimum_hours,
                "below_target": total < employee.target_hours,
                "below_requested": total < employee.requested_hours,
            }
        )
    return rows


# Validate and atomically replace the public snapshot from the saved draft.
# Inputs: schedule: persisted WeeklySchedule; requires draft shifts and related employee validation data.
# Output: Returns the locked, updated schedule; replaces PublishedShift rows and publication metadata, or raises ValidationError.
@transaction.atomic
def publish_schedule(schedule):
    schedule = WeeklySchedule.objects.select_for_update().get(pk=schedule.pk)
    shifts = list(schedule.shifts.select_related("employee__user"))
    for shift in shifts:
        shift.full_clean()
    schedule.published_shifts.all().delete()
    PublishedShift.objects.bulk_create(
        [
            PublishedShift(
                schedule=schedule,
                employee=s.employee,
                day=s.day,
                start_time=s.start_time,
                end_time=s.end_time,
                role=s.employee.role,
                position=s.position,
                manager_coverage=s.manager_coverage,
            )
            for s in shifts
        ]
    )
    schedule.published = True
    schedule.published_at = timezone.now()
    schedule.published_revision = schedule.revision
    schedule.save(update_fields=["published", "published_at", "published_revision"])
    return schedule


# Construct and validate an automatic shift for a staffing requirement.
# Inputs: slot: CoverageSlot with schedule, day, times, and role; employee: candidate EmployeeProfile.
# Output: Returns (unsaved generated shift, []) on success or (None, validation messages) on failure.
def _candidate(slot, employee):
    shift = ScheduledShift(
        schedule=slot.schedule,
        employee=employee,
        day=slot.day,
        start_time=slot.start_time,
        end_time=slot.end_time,
        source="generated",
        position="shift_lead" if slot.role == "manager" else slot.role,
        manager_coverage=slot.role == "manager",
    )
    try:
        shift.full_clean()
        return shift, []
    except ValidationError as exc:
        return None, exc.messages


# Fill whole staffing requirements while preserving every existing draft shift.
# Inputs: schedule: persisted WeeklySchedule; reads requirements, active employees, qualifications, availability, and conflicts.
# Output: Returns warning strings; inserts generated shifts, allows at most one new shift per employee/day, and advances revision.
@transaction.atomic
def generate_schedule(schedule):
    """Fill whole staffing blocks, adding at most one shift per employee/day."""
    schedule = WeeklySchedule.objects.select_for_update().get(pk=schedule.pk)
    employees = list(
        EmployeeProfile.objects.filter(user__is_active=True)
        .select_related("user")
        .order_by("employee_id")
    )
    slots = list(schedule.coverage_slots.all())
    busy = set(schedule.shifts.values_list("employee_id", "day"))

    # Count currently free employees who can satisfy a whole staffing block.
    # Inputs: slot: CoverageSlot; captures the outer employees list and busy employee/day set; uses candidate validation.
    # Output: Returns an integer used to prioritize requirements with fewer eligible employees.
    def eligible_count(slot):
        return sum(
            _candidate(slot, e)[0] is not None
            for e in employees
            if slot.can_be_covered_by(e) and (e.pk, slot.day) not in busy
        )

    # Prioritize hard-to-fill requirements, then longer blocks and deterministic weekday/time/category order.
    # Inputs: Sort-key callback takes slot: CoverageSlot; captures eligible_count, employee/busy state, and time helpers.
    # Output: Returns a priority tuple; slots.sort reorders the requirement list in place before matching and generation.
    slots.sort(
        key=lambda slot: (
            eligible_count(slot),
            -duration_hours(slot.start_time, slot.end_time),
            DAY_INDEX[slot.day],
            slot.start_time,
            slot.role,
            slot.pk,
        )
    )
    # Match saved employees to individual requirements. Augmenting paths keep a
    # flexible saved shift from taking the only match for another requirement.
    units = [slot for slot in slots for _ in range(slot.required_count)]
    options = [
        sorted(
            {
                (s.employee_id, slot.day)
                for s in _covering_shifts(schedule, slot)
                if not s.hard_conflict_messages
            }
        )
        for slot in units
    ]
    matched = {}

    # Assign saved employee/day coverage to requirement units using augmenting paths.
    # Inputs: index: unit index; seen: mutable visited employee/day set; captures options and mutable matched mapping.
    # Output: Returns whether a match was found; updates seen and matched, potentially reassigning an earlier unit.
    def match(index, seen):
        for employee_day in options[index]:
            if employee_day in seen:
                continue
            seen.add(employee_day)
            if employee_day not in matched or match(matched[employee_day], seen):
                matched[employee_day] = index
                return True
        return False

    for index in range(len(units)):
        match(index, set())
    filled = Counter(units[index].pk for index in matched.values())
    warnings = []
    for shift in schedule.shifts.select_related("employee__user"):
        if shift.hard_conflict_messages:
            warnings.append(
                f"Saved shift for {shift.employee.display_name} on {shift.shift_date} needs correction: {'; '.join(shift.hard_conflict_messages)}"
            )
    for slot in slots:
        while filled[slot.pk] < slot.required_count:
            candidates = []
            reasons = Counter()
            for employee in employees:
                if not slot.can_be_covered_by(employee):
                    continue
                if (employee.pk, slot.day) in busy:
                    reasons.update(["Employee already has a shift on this day."])
                    continue
                shift, errors = _candidate(slot, employee)
                if errors:
                    reasons.update(errors)
                    continue
                existing = list(schedule.shifts.filter(employee=employee))
                hours = sum((s.hours for s in existing), Decimal(0))
                rank = (
                    hours >= employee.minimum_hours,
                    hours >= employee.target_hours,
                    hours >= employee.requested_hours,
                    len(existing),
                    hours,
                    employee.employee_id,
                )
                candidates.append((rank, shift))
            if not candidates:
                explanation = (
                    "; ".join(
                        f"{reason} ({count})"
                        for reason, count in sorted(reasons.items())
                    )
                    or "No additional active employees match this role."
                )
                warnings.append(
                    f"{slot.shift_date} {format_clock(slot.start_time)}–{format_clock(slot.end_time, end=True)} {slot.get_role_display()}: {slot.required_count - filled[slot.pk]} unfilled. {explanation}"
                )
                break
            # Order valid generated assignments by their precomputed employee-hour ranking.
            # Inputs: Sort-key callback takes item: (rank tuple, unsaved shift) candidate pair.
            # Output: Returns item[0]; candidates.sort orders the list in place so the first entry is selected.
            candidates.sort(key=lambda item: item[0])
            chosen = candidates[0][1]
            chosen.save()
            busy.add((chosen.employee_id, chosen.day))
            filled[slot.pk] += 1
    mark_changed(schedule)
    return warnings
