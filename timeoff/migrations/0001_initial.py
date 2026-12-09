import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):
    initial = True

    dependencies = [
        ("accounts", "0008_expand_roles"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.SeparateDatabaseAndState(
            database_operations=[],
            state_operations=[
                migrations.CreateModel(
                    name="TimeOffRequest",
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
                        ("date_requested", models.DateField()),
                        ("reason", models.TextField(blank=True)),
                        (
                            "status",
                            models.CharField(
                                choices=[
                                    ("pending", "Pending"),
                                    ("approved", "Approved"),
                                    ("denied", "Denied"),
                                ],
                                default="pending",
                                max_length=20,
                            ),
                        ),
                        ("submitted_at", models.DateTimeField(auto_now_add=True)),
                        (
                            "employee",
                            models.ForeignKey(
                                on_delete=django.db.models.deletion.CASCADE,
                                to="accounts.employeeprofile",
                            ),
                        ),
                    ],
                    options={
                        "db_table": "accounts_timeoffrequest",
                        "ordering": ["-submitted_at"],
                    },
                ),
            ],
        ),
        migrations.AddField(
            model_name="timeoffrequest",
            name="reviewed_at",
            field=models.DateTimeField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name="timeoffrequest",
            name="reviewed_by",
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name="reviewed_time_off_requests",
                to=settings.AUTH_USER_MODEL,
            ),
        ),
    ]
