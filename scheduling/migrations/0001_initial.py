from django.db import migrations, models
import django.db.models.deletion


def create_schedule_tables(apps, schema_editor):
    WeeklySchedule = apps.get_model("scheduling", "WeeklySchedule")
    ScheduledShift = apps.get_model("scheduling", "ScheduledShift")
    existing_tables = schema_editor.connection.introspection.table_names()

    if WeeklySchedule._meta.db_table not in existing_tables:
        schema_editor.create_model(WeeklySchedule)
    if ScheduledShift._meta.db_table not in existing_tables:
        schema_editor.create_model(ScheduledShift)


class Migration(migrations.Migration):
    initial = True

    dependencies = [
        ("accounts", "0008_expand_roles"),
    ]

    operations = [
        migrations.SeparateDatabaseAndState(
            database_operations=[],
            state_operations=[
                migrations.CreateModel(
                    name="WeeklySchedule",
                    fields=[
                        (
                            "id",
                            models.BigAutoField(
                                auto_created=True,
                                primary_key=True,
                                serialize=False,
                                verbose_name="ID",
                            ),
                        ),
                        ("week_start", models.DateField(unique=True)),
                        ("published", models.BooleanField(default=False)),
                    ],
                    options={
                        "db_table": "accounts_weeklyschedule",
                        "ordering": ["-week_start"],
                    },
                ),
                migrations.CreateModel(
                    name="ScheduledShift",
                    fields=[
                        (
                            "id",
                            models.BigAutoField(
                                auto_created=True,
                                primary_key=True,
                                serialize=False,
                                verbose_name="ID",
                            ),
                        ),
                        (
                            "day",
                            models.CharField(
                                choices=[
                                    ("monday", "Monday"),
                                    ("tuesday", "Tuesday"),
                                    ("wednesday", "Wednesday"),
                                    ("thursday", "Thursday"),
                                    ("friday", "Friday"),
                                    ("saturday", "Saturday"),
                                    ("sunday", "Sunday"),
                                ],
                                max_length=20,
                            ),
                        ),
                        ("start_time", models.TimeField()),
                        ("end_time", models.TimeField()),
                        (
                            "employee",
                            models.ForeignKey(
                                on_delete=django.db.models.deletion.CASCADE,
                                related_name="scheduled_shifts",
                                to="accounts.employeeprofile",
                            ),
                        ),
                        (
                            "schedule",
                            models.ForeignKey(
                                on_delete=django.db.models.deletion.CASCADE,
                                related_name="shifts",
                                to="scheduling.weeklyschedule",
                            ),
                        ),
                    ],
                    options={
                        "db_table": "accounts_scheduledshift",
                        "ordering": ["schedule", "day", "start_time"],
                    },
                ),
            ],
        ),
    ]
