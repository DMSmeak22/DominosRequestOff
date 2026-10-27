from django.db.models.signals import post_save
from django.dispatch import receiver
from django.contrib.auth.models import User
from .models import EmployeeProfile
from uuid import uuid4


# Create the default employee profile for a newly saved user.
# Inputs: sender: User model; instance: saved user; created: creation flag; **kwargs: signal metadata.
# Output: Returns None; when created is True, inserts an insider profile with a unique employee ID.
@receiver(post_save, sender=User)
def create_employee_profile(sender, instance, created, **kwargs):
    if created:
        EmployeeProfile.objects.create(
            user=instance,
            employee_id=(
                instance.username
                if len(instance.username) <= 20
                and not EmployeeProfile.objects.filter(
                    employee_id=instance.username
                ).exists()
                else uuid4().hex[:20]
            ),
            role="insider",
        )
