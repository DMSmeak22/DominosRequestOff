from django.contrib.auth.models import User
from django.db import models
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator


class EmployeeProfile(models.Model):
    ROLE_CHOICES = (
        ("insider", "Insider"),
        ("driver", "Driver"),
        ("assistant_man", "Assistant Manager"),
        ("gen_man", "General Manager"),
    )

    MANAGER_ROLES = {"assistant_man", "gen_man"}

    user = models.OneToOneField(User, on_delete=models.CASCADE)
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
        return f"{self.user.username} - {self.role}"

    @property
    def display_name(self):
        return self.preferred_name or self.user.get_full_name() or self.user.username

    @property
    def is_manager(self):
        return self.role in self.MANAGER_ROLES

    @property
    def is_assistant_manager(self):
        return self.role == "assistant_man"

    @property
    def is_general_manager(self):
        return self.role == "gen_man"
