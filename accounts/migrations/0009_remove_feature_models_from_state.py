from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [
        ("accounts", "0008_expand_roles"),
        ("availability", "0001_initial"),
        ("timeoff", "0001_initial"),
        ("scheduling", "0001_initial"),
    ]

    operations = [
        migrations.SeparateDatabaseAndState(
            database_operations=[],
            state_operations=[
                migrations.DeleteModel(name="Availability"),
                migrations.DeleteModel(name="TimeOffRequest"),
                migrations.DeleteModel(name="WeeklySchedule"),
                migrations.DeleteModel(name="ScheduledShift"),
            ],
        ),
    ]
