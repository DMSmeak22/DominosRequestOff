from django import forms
from core.forms import TwelveHourTimeField
from core.time_utils import END_TIME_HELP, valid_interval

from .models import Availability
from datetime import time


class AvailabilityTimeField(forms.TypedChoiceField):
    # Initialize an optional time selector with quarter-hour choices.
    # Inputs: self: field; end: whether midnight should be labeled as the end of the day.
    # Output: Returns None; configures choices and coercion from ISO text to datetime.time or None.
    def __init__(self, *, end=False):
        self.end = end
        # Coerce nonempty ISO option values into stored clock times.
        # Inputs: Coercion callback receives value: selected ISO time text; the enclosing call initializes the optional field.
        # Output: Callback returns datetime.time or raises ValueError for invalid text; blank field input resolves to None.
        super().__init__(
            required=False,
            coerce=lambda value: time.fromisoformat(value),
            empty_value=None,
        )
        self.set_choices()

    # Populate time choices while retaining any saved off-increment time.
    # Inputs: self: field with end flag; saved: optional datetime.time value to include.
    # Output: Returns None; replaces choices with a blank option and sorted ISO-value/AM-PM-label pairs.
    def set_choices(self, saved=None):
        values = {time(m // 60, m % 60) for m in range(0, 1440, 15)}
        if saved is not None:
            values.add(saved)
        self.choices = [("", "Choose time")] + [
            (
                t.isoformat(),
                t.strftime("%I:%M %p").lstrip("0")
                + (" (end of day)" if self.end and t == time(0) else ""),
            )
            for t in sorted(values)
        ]

    # Convert a saved time into the selector option format.
    # Inputs: self: field; value: datetime.time or an already prepared form value.
    # Output: Returns ISO time text for time objects, otherwise returns value unchanged.
    def prepare_value(self, value):
        return value.isoformat() if isinstance(value, time) else value

    # Normalize submitted times and validate membership in the available choices.
    # Inputs: self: field with populated choices; value: submitted ISO or compatible AM/PM text, or blank.
    # Output: Returns datetime.time or None; raises ValidationError for invalid or unlisted choices.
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

    # Initialize availability controls with any existing saved times.
    # Inputs: self: form; *args/**kwargs: ModelForm data, instance, prefix, and other options.
    # Output: Returns None; adds saved start/end values to the corresponding choice lists.
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for name in ("start_time", "end_time"):
            self.fields[name].set_choices(getattr(self.instance, name, None))

    class Meta:
        model = Availability
        fields = ["is_available", "start_time", "end_time"]

    # Validate available-day intervals and clear times for unavailable days.
    # Inputs: self: bound form with is_available, start_time, and end_time fields.
    # Output: Returns cleaned data with cleared unavailable-day times; raises ValidationError for missing or reversed times.
    def clean(self):
        cleaned_data = super().clean()
        is_available = cleaned_data.get("is_available")
        start_time = cleaned_data.get("start_time")
        end_time = cleaned_data.get("end_time")

        if is_available:
            if not start_time or not end_time:
                raise forms.ValidationError(
                    "Available days need both a start and end time."
                )
            if not valid_interval(start_time, end_time):
                raise forms.ValidationError("Start time must be earlier than end time.")
        else:
            cleaned_data["start_time"] = None
            cleaned_data["end_time"] = None

        return cleaned_data
