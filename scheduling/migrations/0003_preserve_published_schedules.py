from django.db import migrations
from django.utils import timezone


def snapshot_published(apps, schema_editor):
    Schedule = apps.get_model("scheduling", "WeeklySchedule")
    Shift = apps.get_model("scheduling", "ScheduledShift")
    Published = apps.get_model("scheduling", "PublishedShift")
    alias = schema_editor.connection.alias
    for schedule in Schedule.objects.using(alias).filter(published=True):
        Published.objects.using(alias).bulk_create(
            [
                Published(
                    schedule_id=schedule.pk,
                    employee_id=shift.employee_id,
                    day=shift.day,
                    start_time=shift.start_time,
                    end_time=shift.end_time,
                    role=shift.employee.role,
                )
                for shift in Shift.objects.using(alias)
                .filter(schedule_id=schedule.pk)
                .select_related("employee")
            ]
        )
        schedule.published_at = timezone.now()
        schedule.save(using=alias, update_fields=["published_at"])


class Migration(migrations.Migration):
    dependencies = [
        (
            "scheduling",
            "0002_scheduledshift_override_reason_scheduledshift_source_and_more",
        )
    ]
    operations = [migrations.RunPython(snapshot_published, migrations.RunPython.noop)]
