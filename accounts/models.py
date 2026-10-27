from django.contrib.auth.models import User
from django.db import models
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, RegexValidator
from django.contrib.auth.hashers import make_password, check_password


POSITION_CHOICES = [
    ("driver", "Driver"),
    ("insider", "Insider"),
    ("shift_lead", "Shift Lead"),
]


def validate_cover_positions(value):
    positions = {key for key, _ in POSITION_CHOICES}
    if not isinstance(value, list) or any(
        not isinstance(item, str) or item not in positions for item in value
    ):
        raise ValidationError("Select valid positions the employee is able to cover.")


class LoginThrottle(models.Model):
    """Shared authentication counters; keys are HMACs, never raw usernames/IPs."""

    key = models.CharField(max_length=64, primary_key=True)
    scope = models.CharField(
        max_length=7, choices=[("account", "Account"), ("source", "Source")]
    )
    failed_attempts = models.PositiveIntegerField(default=0)
    window_started_at = models.DateTimeField(null=True, blank=True)
    locked_until = models.DateTimeField(null=True, blank=True)
    updated_at = models.DateTimeField()


class EmployeeProfile(models.Model):
    ROLE_CHOICES = (
        ("insider", "Insider"),
        ("driver", "Driver"),
        ("shift_lead", "Shift Lead"),
        ("assistant_man", "Assistant Manager"),
        ("gen_man", "General Manager"),
    )

    MANAGER_ROLES = {"assistant_man", "gen_man"}

    user = models.OneToOneField(User, on_delete=models.SET_NULL, null=True, blank=True)
    archived_name = models.CharField(max_length=300, blank=True)
    clock_employee_id = models.CharField(
        max_length=4,
        blank=True,
        validators=[RegexValidator(r"\A[0-9]{4}\Z", "Enter exactly four digits.")],
    )
    clock_pin_hash = models.CharField(max_length=128, blank=True, editable=False)
    employee_id = models.CharField(max_length=20, unique=True)
    role = models.CharField(max_length=20, choices=ROLE_CHOICES, default="insider")
    able_to_cover = models.JSONField(
        default=list, blank=True, validators=[validate_cover_positions]
    )
    phone_number = models.CharField(max_length=15, blank=True, null=True)
    preferred_name = models.CharField(max_length=50, blank=True, null=True)
    first_login_completed = models.BooleanField(default=False)
    requested_hours = models.PositiveSmallIntegerField(
        default=20, validators=[MaxValueValidator(168)]
    )
    minimum_hours = models.PositiveSmallIntegerField(
        default=0, validators=[MaxValueValidator(168)]
    )
    target_hours = models.PositiveSmallIntegerField(
        default=20, validators=[MaxValueValidator(168)]
    )
    maximum_hours = models.PositiveSmallIntegerField(
        default=40, validators=[MaxValueValidator(168)]
    )

    # Validate the ordering of weekly scheduling hour limits.
    # Inputs: self: EmployeeProfile with minimum_hours, target_hours, and maximum_hours set.
    # Output: Returns None or raises ValidationError when minimum <= target <= maximum is violated.
    def clean(self):
        super().clean()
        if not self.minimum_hours <= self.target_hours <= self.maximum_hours:
            raise ValidationError("Hours must satisfy minimum <= target <= maximum.")

    # Build a readable label for an employee profile.
    # Inputs: self: EmployeeProfile; uses display_name and role.
    # Output: Returns a string containing the employee name and role.
    def __str__(self):
        return f"{self.display_name} - {self.role}"

    # Choose the retained, preferred, or account name for display.
    # Inputs: self: EmployeeProfile with optional archived_name, preferred_name, and linked user.
    # Output: Returns a name string, falling back to the username or Deleted account.
    @property
    def display_name(self):
        return (
            self.archived_name
            or self.preferred_name
            or (
                self.user.get_full_name() or self.user.username
                if self.user_id
                else "Deleted account"
            )
        )

    # Hash a replacement time-clock PIN on the profile.
    # Inputs: self: EmployeeProfile; value: raw PIN passed to Django password hashing.
    # Output: Returns None; updates clock_pin_hash in memory; the caller must save the profile.
    def set_clock_pin(self, value):
        self.clock_pin_hash = make_password(value)

    # Verify a supplied PIN against the stored hash.
    # Inputs: self: EmployeeProfile; value: raw candidate PIN; requires Django password hashers.
    # Output: Returns a boolean; False when no stored hash exists.
    def check_clock_pin(self, value):
        return bool(self.clock_pin_hash) and check_password(value, self.clock_pin_hash)

    # Combine primary-role qualifications with the GM's additional cover positions.
    # Inputs: self: EmployeeProfile with role and able_to_cover.
    # Output: Returns distinct position keys, retaining the role's existing qualifications.
    @property
    def qualified_positions(self):
        # Preserve the original role-based qualifications; managers cover inside work.
        positions = {
            "driver": ["driver"],
            "insider": ["insider"],
            "shift_lead": ["insider", "shift_lead"],
        }.get(self.role, ["insider", "shift_lead"] if self.is_manager else [])
        return positions + [
            key
            for key, _ in POSITION_CHOICES
            if key in self.able_to_cover and key not in positions
        ]

    # Choose the initial shift position for this employee.
    # Inputs: self: EmployeeProfile with role.
    # Output: Returns driver, insider, or shift_lead; manager and other roles default to shift_lead.
    @property
    def default_position(self):
        return (
            self.role
            if self.role in {"driver", "insider", "shift_lead"}
            else "shift_lead"
        )

    # Identify roles allowed to access manager pages.
    # Inputs: self: EmployeeProfile; compares role with MANAGER_ROLES.
    # Output: Returns True for Assistant or General Managers, otherwise False.
    @property
    def is_manager(self):
        return self.role in self.MANAGER_ROLES

    # Identify an Assistant Manager profile.
    # Inputs: self: EmployeeProfile with role.
    # Output: Returns whether role equals assistant_man.
    @property
    def is_assistant_manager(self):
        return self.role == "assistant_man"

    # Identify a General Manager profile.
    # Inputs: self: EmployeeProfile with role.
    # Output: Returns whether role equals gen_man.
    @property
    def is_general_manager(self):
        return self.role == "gen_man"
