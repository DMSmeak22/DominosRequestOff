from django.db import migrations, models


def move_district_managers_to_assistant(apps, schema_editor):
    EmployeeProfile = apps.get_model("accounts", "EmployeeProfile")
    EmployeeProfile.objects.filter(role="district_man").update(role="assistant_man")


class Migration(migrations.Migration):
    dependencies = [
        ("accounts", "0009_remove_feature_models_from_state"),
    ]

    operations = [
        migrations.RunPython(
            move_district_managers_to_assistant, migrations.RunPython.noop
        ),
        migrations.AlterField(
            model_name="employeeprofile",
            name="role",
            field=models.CharField(
                choices=[
                    ("insider", "Insider"),
                    ("driver", "Driver"),
                    ("assistant_man", "Assistant Manager"),
                    ("gen_man", "General Manager"),
                ],
                default="insider",
                max_length=20,
            ),
        ),
    ]
