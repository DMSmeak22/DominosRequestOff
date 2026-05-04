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
    preferred_name = models.CharField(max_length=50, blank=True, null=True)
    first_login_completed = models.BooleanField(default=False)

    def __str__(self):
        return f"{self.user.username} - {self.role}"
    

#availability model
class Availability(models.Model):
    DAY_CHOICES = [
        ('monday', 'Monday'),
        ('tuesday', 'Tuesday'),
        ('wednesday', 'Wednesday'),
        ('thursday', 'Thursday'),
        ('friday', 'Friday'),
        ('saturday', 'Saturday'),
        ('sunday', 'Sunday'),
    ]

    employee = models.ForeignKey(EmployeeProfile, on_delete=models.CASCADE)
    day = models.CharField(max_length=20, choices=DAY_CHOICES)
    is_available = models.BooleanField(default=False)
    start_time = models.TimeField(blank=True, null=True)
    end_time = models.TimeField(blank=True, null=True)

    class Meta:
        unique_together = ('employee', 'day')

    def __str__(self):
        return f"{self.employee.user.username} - {self.day}"
    
#request off model. holds all information for a request off submission
class TimeOffRequest(models.Model):
    STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('approved', 'Approved'),
        ('denied', 'Denied'),
    ]

    employee = models.ForeignKey(EmployeeProfile, on_delete=models.CASCADE)
    date_requested = models.DateField()
    reason = models.TextField(blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    submitted_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.employee.user.username} - {self.date_requested} - {self.status}"