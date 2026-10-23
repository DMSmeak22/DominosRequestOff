from datetime import timedelta
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator, MaxValueValidator
from django.db import models

from accounts.models import EmployeeProfile
from availability.models import Availability
from timeoff.models import TimeOffRequest
from core.time_utils import (
    EARLIEST_SHIFT_START, SCHEDULING_HOURS_ERROR, duration_hours,
    interval_contains, intervals_overlap, valid_interval,
)

DAY_INDEX = {key: index for index, (key, _) in enumerate(Availability.DAY_CHOICES)}
POSITION_CHOICES = [("driver", "Driver"), ("insider", "Insider"), ("shift_lead", "Shift Lead")]
COVERAGE_CHOICES = POSITION_CHOICES + [("manager", "Manager")]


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

    def __str__(self):
        return f"Week of {self.week_start}"

    @property
    def has_draft_changes(self):
        return not self.published or self.revision != self.published_revision


class ScheduledShift(models.Model):
    DAY_INDEX = DAY_INDEX
    schedule = models.ForeignKey(WeeklySchedule, on_delete=models.CASCADE, related_name="shifts")
    employee = models.ForeignKey(EmployeeProfile, on_delete=models.CASCADE, related_name="scheduled_shifts")
    day = models.CharField(max_length=20, choices=Availability.DAY_CHOICES)
    start_time = models.TimeField()
    end_time = models.TimeField()
    source = models.CharField(max_length=10, choices=[("manual", "Manual"), ("generated", "Generated")], default="manual")
    override_reason = models.CharField(max_length=300, blank=True)
    position = models.CharField(max_length=10, choices=POSITION_CHOICES, default="insider")
    manager_coverage = models.BooleanField(default=False)

    class Meta:
        db_table = "accounts_scheduledshift"
        ordering = ["schedule", "day", "start_time"]

    def __str__(self):
        return f"{self.employee.display_name} - {self.day}"

    @property
    def shift_date(self):
        return self.schedule.week_start + timedelta(days=DAY_INDEX[self.day])

    @property
    def hours(self):
        return duration_hours(self.start_time, self.end_time)

    @property
    def availability_issues(self):
        availability = Availability.objects.filter(employee_id=self.employee_id, day=self.day).first()
        if not availability or not availability.is_available:
            return ["Employee is unavailable on this day."]
        if not interval_contains(availability.start_time, availability.end_time, self.start_time, self.end_time):
            return ["Shift falls outside the employee's availability window."]
        return []

    @property
    def issue_messages(self):
        if not self.employee_id or self.day not in DAY_INDEX or not self.start_time or not self.end_time:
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
            issues.append("Only Assistant Managers and General Managers qualify for manager coverage.")
        if self.schedule_id:
            requests = TimeOffRequest.objects.filter(employee_id=self.employee_id, status="approved", date_requested__lte=self.shift_date)
            if any(item.conflicts_with(self.shift_date, self.start_time, self.end_time) for item in requests):
                issues.append("Employee has approved time off on this date.")
            others = ScheduledShift.objects.filter(schedule_id=self.schedule_id, employee_id=self.employee_id).exclude(pk=self.pk)
            if any(intervals_overlap(self.start_time, self.end_time, item.start_time, item.end_time) for item in others.filter(day=self.day)):
                issues.append("Employee already has an overlapping shift.")
            total = sum((item.hours for item in others), Decimal(0)) + self.hours
            if total > self.employee.maximum_hours:
                issues.append("Shift exceeds the employee's maximum weekly hours.")
        return issues

    @property
    def hard_conflict_messages(self):
        issues = self.issue_messages
        if self.override_reason.strip() and self.source == "manual":
            issues = [item for item in issues if item not in self.availability_issues]
        return issues

    def clean(self):
        super().clean()
        errors = self.hard_conflict_messages
        if errors:
            raise ValidationError(errors)


class PublishedShift(models.Model):
    """Last published snapshot. Editing draft shifts cannot change this table."""
    schedule = models.ForeignKey(WeeklySchedule, on_delete=models.CASCADE, related_name="published_shifts")
    employee = models.ForeignKey(EmployeeProfile, on_delete=models.PROTECT, related_name="published_shifts")
    day = models.CharField(max_length=20, choices=Availability.DAY_CHOICES)
    start_time = models.TimeField()
    end_time = models.TimeField()
    role = models.CharField(max_length=20)
    position = models.CharField(max_length=10, choices=POSITION_CHOICES, default="insider")
    manager_coverage = models.BooleanField(default=False)

    class Meta:
        ordering = ["schedule__week_start", "day", "start_time"]

    @property
    def shift_date(self):
        return self.schedule.week_start + timedelta(days=DAY_INDEX[self.day])

    @property
    def hours(self):
        return duration_hours(self.start_time, self.end_time)


class CoverageSlot(models.Model):
    schedule = models.ForeignKey(WeeklySchedule, on_delete=models.CASCADE, related_name="coverage_slots")
    day = models.CharField(max_length=20, choices=Availability.DAY_CHOICES)
    start_time = models.TimeField()
    end_time = models.TimeField()
    role = models.CharField(max_length=10, choices=COVERAGE_CHOICES)
    required_count = models.PositiveSmallIntegerField(default=1, validators=[MinValueValidator(1), MaxValueValidator(100)])

    class Meta:
        ordering = ["day", "start_time", "role", "pk"]

    @property
    def roles(self):
        return ["assistant_man", "gen_man"] if self.role == "manager" else {"driver": ["driver"], "insider": ["insider", "shift_lead"], "shift_lead": ["shift_lead"]}.get(self.role, [])

    @property
    def shift_date(self):
        return self.schedule.week_start + timedelta(days=DAY_INDEX[self.day])

    def clean(self):
        super().clean()
        if self.start_time and self.end_time:
            if self.start_time < EARLIEST_SHIFT_START or not valid_interval(self.start_time, self.end_time):
                raise ValidationError(SCHEDULING_HOURS_ERROR)


class StaffingTemplateBlock(models.Model):
    day = models.CharField(max_length=20, choices=Availability.DAY_CHOICES)
    start_time = models.TimeField()
    end_time = models.TimeField()
    role = models.CharField(max_length=10, choices=COVERAGE_CHOICES)
    required_count = models.PositiveSmallIntegerField(default=1, validators=[MinValueValidator(1), MaxValueValidator(100)])

    class Meta:
        ordering = ["day", "start_time", "role", "pk"]

    def clean(self):
        super().clean()
        if self.start_time and self.end_time and (self.start_time < EARLIEST_SHIFT_START or not valid_interval(self.start_time, self.end_time)):
            raise ValidationError(SCHEDULING_HOURS_ERROR)
