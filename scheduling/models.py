from datetime import timedelta
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator, MaxValueValidator
from django.db import models

from accounts.models import EmployeeProfile, POSITION_CHOICES
from availability.models import Availability
from timeoff.models import TimeOffRequest
from core.time_utils import (
    EARLIEST_SHIFT_START,
    SCHEDULING_HOURS_ERROR,
    duration_hours,
    interval_contains,
    intervals_overlap,
    valid_interval,
)

DAY_INDEX = {key: index for index, (key, _) in enumerate(Availability.DAY_CHOICES)}
COVERAGE_CHOICES = POSITION_CHOICES + [("manager", "Manager")]
TIME_OFF_CONFLICT = "Employee has approved time off on this date."
OVERLAP_CONFLICT = "Employee already has an overlapping shift."
MAXIMUM_HOURS_CONFLICT = "Shift exceeds the employee's maximum weekly hours."


class WeeklySchedule(models.Model):
    week_start = models.DateField(unique=True)
    published = models.BooleanField(default=False)
    published_at = models.DateTimeField(null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)
    revision = models.PositiveIntegerField(default=0)
    published_revision = models.PositiveIntegerField(default=0)

    class Meta:
        db_table = "accounts_weeklyschedule"
        ordering = ["-week_start"]

    # Build a readable weekly schedule label.
    # Inputs: self: WeeklySchedule with week_start.
    # Output: Returns a Week of string containing the start date.
    def __str__(self):
        return f"Week of {self.week_start}"

    # Determine whether the saved draft differs from the publication state.
    # Inputs: self: WeeklySchedule with published, revision, and published_revision.
    # Output: Returns True for an unpublished week or differing revisions.
    @property
    def has_draft_changes(self):
        return not self.published or self.revision != self.published_revision


class ScheduledShift(models.Model):
    DAY_INDEX = DAY_INDEX
    schedule = models.ForeignKey(
        WeeklySchedule, on_delete=models.CASCADE, related_name="shifts"
    )
    employee = models.ForeignKey(
        EmployeeProfile, on_delete=models.CASCADE, related_name="scheduled_shifts"
    )
    day = models.CharField(max_length=20, choices=Availability.DAY_CHOICES)
    start_time = models.TimeField()
    end_time = models.TimeField()
    source = models.CharField(
        max_length=10,
        choices=[("manual", "Manual"), ("generated", "Generated")],
        default="manual",
    )
    override_reason = models.CharField(max_length=300, blank=True)
    position = models.CharField(
        max_length=10, choices=POSITION_CHOICES, default="insider"
    )
    manager_coverage = models.BooleanField(default=False)

    class Meta:
        db_table = "accounts_scheduledshift"
        ordering = ["schedule", "day", "start_time"]

    # Build a readable draft shift label.
    # Inputs: self: ScheduledShift with linked employee and day.
    # Output: Returns the employee display name and weekday as a string.
    def __str__(self):
        return f"{self.employee.display_name} - {self.day}"

    # Resolve the weekday of a draft shift to a calendar date.
    # Inputs: self: ScheduledShift with valid day key and linked schedule.week_start.
    # Output: Returns a datetime.date within the schedule week.
    @property
    def shift_date(self):
        return self.schedule.week_start + timedelta(days=DAY_INDEX[self.day])

    # Calculate the draft shift wall-clock duration.
    # Inputs: self: ScheduledShift with non-null start_time and end_time.
    # Output: Returns Decimal hours; midnight end is counted as the end of the listed day.
    @property
    def hours(self):
        return duration_hours(self.start_time, self.end_time)

    # Check this shift against the employee saved weekday availability.
    # Inputs: self: ScheduledShift with employee_id, day, and clock boundaries; reads Availability records.
    # Output: Returns a list of availability error strings, or an empty list when the shift fits.
    @property
    def availability_issues(self):
        availability = Availability.objects.filter(
            employee_id=self.employee_id, day=self.day
        ).first()
        if not availability or not availability.is_available:
            return ["Employee is unavailable on this day."]
        if not interval_contains(
            availability.start_time,
            availability.end_time,
            self.start_time,
            self.end_time,
        ):
            return ["Shift falls outside the employee's availability window."]
        return []

    # Collect assignment conflicts before applying manual exceptions.
    # Inputs: self: draft shift; needs valid employee/day/times and related availability, requests, and schedule shifts.
    # Output: Returns error strings for time, status, qualification, availability, time-off, overlap, or weekly-hour conflicts.
    @property
    def issue_messages(self):
        if (
            not self.employee_id
            or self.day not in DAY_INDEX
            or not self.start_time
            or not self.end_time
        ):
            return []
        if not valid_interval(self.start_time, self.end_time):
            return ["Shift start time must be before the end time."]
        issues = self.availability_issues
        if self.start_time < EARLIEST_SHIFT_START:
            issues.append(SCHEDULING_HOURS_ERROR)
        if not self.employee.user_id or not self.employee.user.is_active:
            issues.append("Inactive employees cannot receive new assignments.")
        if self.position not in self.employee.qualified_positions:
            issues.append("Employee is not qualified for this shift position.")
        if self.manager_coverage and not self.employee.is_manager:
            issues.append(
                "Only Assistant Managers and General Managers qualify for manager coverage."
            )
        if self.manager_coverage and self.position == "driver":
            issues.append("Driver shifts count toward driver coverage only.")
        if self.schedule_id:
            requests = TimeOffRequest.objects.filter(
                employee_id=self.employee_id,
                status="approved",
                date_requested__lte=self.shift_date,
            )
            if any(
                item.conflicts_with(self.shift_date, self.start_time, self.end_time)
                for item in requests
            ):
                issues.append(TIME_OFF_CONFLICT)
            others = ScheduledShift.objects.filter(
                schedule_id=self.schedule_id, employee_id=self.employee_id
            ).exclude(pk=self.pk)
            if any(
                intervals_overlap(
                    self.start_time, self.end_time, item.start_time, item.end_time
                )
                for item in others.filter(day=self.day)
            ):
                issues.append(OVERLAP_CONFLICT)
            total = sum((item.hours for item in others), Decimal(0)) + self.hours
            if total > self.employee.maximum_hours:
                issues.append(MAXIMUM_HOURS_CONFLICT)
        return issues

    # Identify an explicit manual scheduling exception.
    # Inputs: self: ScheduledShift with source and override_reason.
    # Output: Returns True only when source is manual and the trimmed reason is nonempty.
    @property
    def has_manual_override(self):
        return self.source == "manual" and bool(self.override_reason.strip())

    # Remove conflicts covered by recorded manual exceptions from assignment issues.
    # Inputs: self: draft shift with issue data; saved shifts may use related manual overlap/weekly-hour exceptions.
    # Output: Returns blocking error strings; availability/time-off waivers require the shift own manual reason.
    @property
    def hard_conflict_messages(self):
        issues = self.issue_messages
        waived = set()
        if self.has_manual_override:
            waived.update(self.availability_issues)
            waived.update([TIME_OFF_CONFLICT, OVERLAP_CONFLICT, MAXIMUM_HOURS_CONFLICT])
        # A manual exception can push the employee's whole week over maximum
        # or overlap a previously saved shift. Do not invalidate the other shift
        # solely because of that authorized exception. New generated candidates
        # have no PK and always retain strict conflict checks.
        elif self.pk and self.schedule_id and self.employee_id:
            others = list(
                ScheduledShift.objects.filter(
                    schedule_id=self.schedule_id,
                    employee_id=self.employee_id,
                ).exclude(pk=self.pk)
            )
            if any(s.has_manual_override for s in others):
                waived.add(MAXIMUM_HOURS_CONFLICT)
            overlapping = [
                s
                for s in others
                if s.day == self.day
                and valid_interval(self.start_time, self.end_time)
                and valid_interval(s.start_time, s.end_time)
                and intervals_overlap(
                    self.start_time, self.end_time, s.start_time, s.end_time
                )
            ]
            if overlapping and all(s.has_manual_override for s in overlapping):
                waived.add(OVERLAP_CONFLICT)
        return [item for item in issues if item not in waived]

    # Enforce assignment rules that remain blocking after manual exceptions.
    # Inputs: self: ScheduledShift with the related data needed by hard_conflict_messages.
    # Output: Returns None or raises ValidationError containing all remaining blocking conflicts.
    def clean(self):
        super().clean()
        errors = self.hard_conflict_messages
        if errors:
            raise ValidationError(errors)


class PublishedShift(models.Model):
    """Last published snapshot. Editing draft shifts cannot change this table."""

    schedule = models.ForeignKey(
        WeeklySchedule, on_delete=models.CASCADE, related_name="published_shifts"
    )
    employee = models.ForeignKey(
        EmployeeProfile, on_delete=models.PROTECT, related_name="published_shifts"
    )
    day = models.CharField(max_length=20, choices=Availability.DAY_CHOICES)
    start_time = models.TimeField()
    end_time = models.TimeField()
    role = models.CharField(max_length=20)
    position = models.CharField(
        max_length=10, choices=POSITION_CHOICES, default="insider"
    )
    manager_coverage = models.BooleanField(default=False)

    class Meta:
        ordering = ["schedule__week_start", "day", "start_time"]

    # Resolve a published snapshot weekday to its calendar date.
    # Inputs: self: PublishedShift with valid day and linked schedule.week_start.
    # Output: Returns the published shift datetime.date.
    @property
    def shift_date(self):
        return self.schedule.week_start + timedelta(days=DAY_INDEX[self.day])

    # Calculate the published shift wall-clock duration.
    # Inputs: self: PublishedShift with non-null start_time and end_time.
    # Output: Returns Decimal hours using end-of-day midnight semantics.
    @property
    def hours(self):
        return duration_hours(self.start_time, self.end_time)


class CoverageSlot(models.Model):
    schedule = models.ForeignKey(
        WeeklySchedule, on_delete=models.CASCADE, related_name="coverage_slots"
    )
    day = models.CharField(max_length=20, choices=Availability.DAY_CHOICES)
    start_time = models.TimeField()
    end_time = models.TimeField()
    role = models.CharField(max_length=10, choices=COVERAGE_CHOICES)
    required_count = models.PositiveSmallIntegerField(
        default=1, validators=[MinValueValidator(1), MaxValueValidator(100)]
    )

    class Meta:
        ordering = ["day", "start_time", "role", "pk"]

    # Determine eligibility from the employee's full position qualifications.
    # Inputs: self: CoverageSlot; employee: EmployeeProfile with primary role and cover positions.
    # Output: Returns whether the employee can fill this requirement without changing account permissions.
    def can_be_covered_by(self, employee):
        if self.role == "manager":
            return employee.is_manager
        return self.role in employee.qualified_positions

    # Resolve a weekly staffing requirement weekday to a calendar date.
    # Inputs: self: CoverageSlot with valid day and linked schedule.week_start.
    # Output: Returns the requirement datetime.date.
    @property
    def shift_date(self):
        return self.schedule.week_start + timedelta(days=DAY_INDEX[self.day])

    # Validate weekly coverage times against the permitted daily interval.
    # Inputs: self: CoverageSlot with optional start_time/end_time; field validation handles missing values.
    # Output: Returns None or raises ValidationError for a start before 12:01 AM or an invalid interval.
    def clean(self):
        super().clean()
        if self.start_time and self.end_time:
            if self.start_time < EARLIEST_SHIFT_START or not valid_interval(
                self.start_time, self.end_time
            ):
                raise ValidationError(SCHEDULING_HOURS_ERROR)


class StaffingTemplateBlock(models.Model):
    day = models.CharField(max_length=20, choices=Availability.DAY_CHOICES)
    start_time = models.TimeField()
    end_time = models.TimeField()
    role = models.CharField(max_length=10, choices=COVERAGE_CHOICES)
    required_count = models.PositiveSmallIntegerField(
        default=1, validators=[MinValueValidator(1), MaxValueValidator(100)]
    )

    class Meta:
        ordering = ["day", "start_time", "role", "pk"]

    # Validate reusable staffing-block times against scheduling hours.
    # Inputs: self: StaffingTemplateBlock with optional start_time/end_time; field validation handles missing values.
    # Output: Returns None or raises ValidationError for a start before 12:01 AM or an invalid interval.
    def clean(self):
        super().clean()
        if (
            self.start_time
            and self.end_time
            and (
                self.start_time < EARLIEST_SHIFT_START
                or not valid_interval(self.start_time, self.end_time)
            )
        ):
            raise ValidationError(SCHEDULING_HOURS_ERROR)
