from django.db import migrations
from django.db.models import F


def backfill_dates(apps, schema_editor):
    Request = apps.get_model("timeoff", "TimeOffRequest")
    Request.objects.using(schema_editor.connection.alias).filter(
        end_date__isnull=True
    ).update(end_date=F("date_requested"))


class Migration(migrations.Migration):
    dependencies = [
        ("timeoff", "0002_timeoffrequest_end_date_timeoffrequest_end_time_and_more")
    ]
    operations = [migrations.RunPython(backfill_dates, migrations.RunPython.noop)]
