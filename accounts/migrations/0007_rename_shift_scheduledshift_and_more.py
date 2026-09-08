from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [
        ("accounts", "0006_schedule_shift"),
    ]

    operations = [
        migrations.RenameModel(
            old_name="Shift",
            new_name="ScheduledShift",
        ),
        migrations.AlterModelTable(
            name="weeklyschedule",
            table="accounts_weeklyschedule",
        ),
        migrations.AlterModelTable(
            name="scheduledshift",
            table="accounts_scheduledshift",
        ),
    ]
