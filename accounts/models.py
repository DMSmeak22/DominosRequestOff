from django.db import models
from django.contrib.auth.models import User

# Create your models here.

#profile for all employees, including admin and regular
class EmployeeProfile(models.Model):
    #role choices for each employee
    ROLE_CHOICES = (
        ('insider', 'Insider'),
        ('driver', 'Driver'),
        ('gen_man', 'General Manager'),
    )

    user = models.OneToOneField(User, on_delete=models.CASCADE)
    employee_id = models.CharField(max_length=20, unique=True)
    role = models.CharField(max_length=20, choices=ROLE_CHOICES, default='insider')
    phone_number = models.CharField(max_length=15, blank=True, null=True)
    first_login_completed = models.BooleanField(default=False)

    def __str__(self):
        return f"{self.user.username} - {self.role}"