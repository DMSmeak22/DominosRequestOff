from django import forms
from core.forms import TwelveHourTimeField
from core.time_utils import END_TIME_HELP, valid_interval

from .models import Availability


class AvailabilityForm(forms.ModelForm):
    start_time = TwelveHourTimeField(required=False, help_text="Use AM or PM, for example 9:30 AM.")
    end_time = TwelveHourTimeField(required=False, help_text=END_TIME_HELP)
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
