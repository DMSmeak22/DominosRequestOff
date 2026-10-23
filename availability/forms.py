from django import forms
from core.forms import TwelveHourTimeField
from core.time_utils import END_TIME_HELP, valid_interval

from .models import Availability
from datetime import time


class AvailabilityTimeField(forms.TypedChoiceField):
    def __init__(self, *, end=False):
        self.end = end
        super().__init__(required=False, coerce=lambda value: time.fromisoformat(value), empty_value=None)
        self.set_choices()

    def set_choices(self, saved=None):
        values = {time(m // 60, m % 60) for m in range(0, 1440, 15)}
        if saved is not None:
            values.add(saved)
        self.choices = [("", "Choose time")] + [(t.isoformat(), t.strftime("%I:%M %p").lstrip("0") + (" (end of day)" if self.end and t == time(0) else "")) for t in sorted(values)]

    def prepare_value(self, value):
        return value.isoformat() if isinstance(value, time) else value

    def clean(self, value):
        # Accept equivalent AM/PM values from existing clients, but only listed times.
        if value:
            try:
                value = TwelveHourTimeField().clean(value).isoformat()
            except forms.ValidationError:
                pass
        return super().clean(value)


class AvailabilityForm(forms.ModelForm):
    start_time = AvailabilityTimeField()
    end_time = AvailabilityTimeField(end=True)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for name in ("start_time", "end_time"):
            self.fields[name].set_choices(getattr(self.instance, name, None))
    class Meta:
        model = Availability
        fields = ["is_available", "start_time", "end_time"]

    def clean(self):
        cleaned_data = super().clean()
        is_available = cleaned_data.get("is_available")
        start_time = cleaned_data.get("start_time")
        end_time = cleaned_data.get("end_time")

        if is_available:
            if not start_time or not end_time:
                raise forms.ValidationError("Available days need both a start and end time.")
            if not valid_interval(start_time, end_time):
                raise forms.ValidationError("Start time must be earlier than end time.")
        else:
            cleaned_data["start_time"] = None
            cleaned_data["end_time"] = None

        return cleaned_data
