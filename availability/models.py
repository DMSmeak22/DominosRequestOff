from django.db import models

from accounts.models import EmployeeProfile


class Availability(models.Model):
    DAY_CHOICES = [
        ("monday", "Monday"),
        ("tuesday", "Tuesday"),
        ("wednesday", "Wednesday"),
        ("thursday", "Thursday"),
        ("friday", "Friday"),
        ("saturday", "Saturday"),
        ("sunday", "Sunday"),
    ]

    employee = models.ForeignKey(EmployeeProfile, on_delete=models.CASCADE)
    day = models.CharField(max_length=20, choices=DAY_CHOICES)
    is_available = models.BooleanField(default=False)
    start_time = models.TimeField(blank=True, null=True)
    end_time = models.TimeField(blank=True, null=True)

    class Meta:
        unique_together = ("employee", "day")
        ordering = ["employee", "day"]
        db_table = "accounts_availability"

    # Build a readable employee/day availability label.
    # Inputs: self: Availability with a linked employee and day key.
    # Output: Returns the employee display name and weekday as a string.
    def __str__(self):
        return f"{self.employee.display_name} - {self.day}"
