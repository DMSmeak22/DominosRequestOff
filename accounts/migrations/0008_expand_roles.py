from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("accounts", "0007_rename_shift_scheduledshift_and_more"),
    ]

    operations = [
        migrations.AlterField(
            model_name="employeeprofile",
            name="role",
            field=models.CharField(
                choices=[
                    ("insider", "Insider"),
                    ("driver", "Driver"),
                    ("assistant_man", "Assistant Manager"),
                    ("gen_man", "General Manager"),
                    ("district_man", "District Manager"),
                ],
                default="insider",
                max_length=20,
            ),
        ),
    ]
