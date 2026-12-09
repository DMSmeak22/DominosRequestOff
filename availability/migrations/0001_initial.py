import django.db.models.deletion
from django.db import migrations, models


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
                    name="Availability",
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
                        ("is_available", models.BooleanField(default=False)),
                        ("start_time", models.TimeField(blank=True, null=True)),
                        ("end_time", models.TimeField(blank=True, null=True)),
                        (
                            "employee",
                            models.ForeignKey(
                                on_delete=django.db.models.deletion.CASCADE,
                                to="accounts.employeeprofile",
                            ),
                        ),
                    ],
                    options={
                        "db_table": "accounts_availability",
                        "ordering": ["employee", "day"],
                        "unique_together": {("employee", "day")},
                    },
                ),
            ],
        ),
    ]
