from django.contrib.auth.models import User
from django.db import models
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, RegexValidator
from django.contrib.auth.hashers import make_password, check_password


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
    clock_employee_id = models.CharField(max_length=4, blank=True, validators=[RegexValidator(r"\A[0-9]{4}\Z", "Enter exactly four digits.")])
    clock_pin_hash = models.CharField(max_length=128, blank=True, editable=False)
    employee_id = models.CharField(max_length=20, unique=True)
    role = models.CharField(max_length=20, choices=ROLE_CHOICES, default="insider")
    phone_number = models.CharField(max_length=15, blank=True, null=True)
    preferred_name = models.CharField(max_length=50, blank=True, null=True)
    first_login_completed = models.BooleanField(default=False)
    requested_hours = models.PositiveSmallIntegerField(default=20, validators=[MaxValueValidator(168)])
    minimum_hours = models.PositiveSmallIntegerField(default=0, validators=[MaxValueValidator(168)])
    target_hours = models.PositiveSmallIntegerField(default=20, validators=[MaxValueValidator(168)])
    maximum_hours = models.PositiveSmallIntegerField(default=40, validators=[MaxValueValidator(168)])

    def clean(self):
        super().clean()
        if not self.minimum_hours <= self.target_hours <= self.maximum_hours:
            raise ValidationError("Hours must satisfy minimum <= target <= maximum.")

    def __str__(self):
        return f"{self.display_name} - {self.role}"

    @property
    def display_name(self):
        return self.archived_name or self.preferred_name or (self.user.get_full_name() or self.user.username if self.user_id else "Deleted account")

    def set_clock_pin(self, value):
        self.clock_pin_hash = make_password(value)

    def check_clock_pin(self, value):
        return bool(self.clock_pin_hash) and check_password(value, self.clock_pin_hash)

    @property
    def qualified_positions(self):
        # Preserve the original role-based qualifications; managers cover inside work.
        return {"driver": ["driver"], "insider": ["insider"], "shift_lead": ["insider", "shift_lead"]}.get(self.role, ["insider", "shift_lead"] if self.is_manager else [])

    @property
    def default_position(self):
        return self.role if self.role in {"driver", "insider", "shift_lead"} else "shift_lead"

    @property
    def is_manager(self):
        return self.role in self.MANAGER_ROLES

    @property
    def is_assistant_manager(self):
        return self.role == "assistant_man"

    @property
    def is_general_manager(self):
        return self.role == "gen_man"
