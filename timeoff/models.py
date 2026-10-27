from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone

from accounts.models import EmployeeProfile
from core.time_utils import format_clock, intervals_overlap, valid_interval


class TimeOffRequest(models.Model):
    STATUS_CHOICES = [
        ("pending", "Pending"),
        ("approved", "Approved"),
        ("denied", "Denied"),
    ]

    employee = models.ForeignKey(EmployeeProfile, on_delete=models.CASCADE)
    date_requested = models.DateField()
    end_date = models.DateField(blank=True, null=True)
    full_day = models.BooleanField(default=True)
    start_time = models.TimeField(blank=True, null=True)
    end_time = models.TimeField(blank=True, null=True)
    reason = models.TextField(blank=True)
    denial_reason = models.TextField(blank=True, max_length=2000)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="pending")
    submitted_at = models.DateTimeField(auto_now_add=True)
    reviewed_at = models.DateTimeField(blank=True, null=True)
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        blank=True,
        null=True,
        on_delete=models.SET_NULL,
        related_name="reviewed_time_off_requests",
    )

    class Meta:
        db_table = "accounts_timeoffrequest"
        ordering = ["-submitted_at"]

    # Build a readable summary of a time-off request.
    # Inputs: self: request model with employee, date_requested, and status.
    # Output: Returns a string containing the employee name, start date, and status.
    def __str__(self):
        return f"{self.employee.display_name} - {self.date_requested} - {self.status}"

    # Normalize request dates/times and reject invalid or overlapping active requests.
    # Inputs: self: TimeOffRequest with dates, full_day, times, employee, and status; queries existing employee requests.
    # Output: Returns None; fills end_date and clears full-day times; raises ValidationError for date, time, or overlap errors.
    def clean(self):
        super().clean()
        if not self.date_requested:
            return
        if self._state.adding and self.date_requested < timezone.localdate():
            raise ValidationError(
                {"date_requested": "Request-off dates must be today or later."}
            )
        self.end_date = self.end_date or self.date_requested
        if self.end_date < self.date_requested:
            raise ValidationError(
                {"end_date": "End date must be on or after the start date."}
            )
        if self.full_day:
            self.start_time = self.end_time = None
        elif not valid_interval(self.start_time, self.end_time):
            raise ValidationError(
                "Partial days require a start time earlier than the end time."
            )
        if not self.employee_id or self.status == "denied":
            return
        others = TimeOffRequest.objects.filter(
            employee_id=self.employee_id,
            date_requested__lte=self.end_date,
            status__in=["pending", "approved"],
        ).exclude(pk=self.pk)
        for other in others:
            if (other.end_date or other.date_requested) < self.date_requested:
                continue
            if (
                self.full_day
                or other.full_day
                or intervals_overlap(
                    self.start_time, self.end_time, other.start_time, other.end_time
                )
            ):
                raise ValidationError(
                    {
                        "date_requested": "You already have an active request overlapping these dates and times."
                    }
                )

    # Check whether this request conflicts with a dated shift interval.
    # Inputs: self: request with valid dates/times; shift_date: date; start/end: shift datetime.time boundaries.
    # Output: Returns a boolean for inclusive date overlap and full-day or clock-time overlap; does not filter request status.
    def conflicts_with(self, shift_date, start, end):
        return self.date_requested <= shift_date <= (
            self.end_date or self.date_requested
        ) and (
            self.full_day
            or intervals_overlap(self.start_time, self.end_time, start, end)
        )

    # Describe the request date range and recurring daily time period.
    # Inputs: self: request with start date, optional end date, full_day flag, and optional times.
    # Output: Returns a readable full-day or partial-day period string with midnight-aware end formatting.
    @property
    def period_label(self):
        label = str(self.date_requested)
        if self.end_date and self.end_date != self.date_requested:
            label += f" through {self.end_date}"
        if not self.full_day and self.start_time and self.end_time:
            label += f" ({format_clock(self.start_time)}–{format_clock(self.end_time, end=True)} each day)"
        else:
            label += " (full day)"
        return label
