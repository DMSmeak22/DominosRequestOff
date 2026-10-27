from django import forms
from core.forms import TwelveHourTimeField
from core.time_utils import END_TIME_HELP

from availability.models import Availability

from .models import ScheduledShift, WeeklySchedule, CoverageSlot, StaffingTemplateBlock


class WeeklyScheduleForm(forms.ModelForm):
    class Meta:
        model = WeeklySchedule
        fields = ["week_start"]
        widgets = {
            "week_start": forms.DateInput(attrs={"type": "date"}),
        }


class ScheduledShiftForm(forms.ModelForm):
    start_time = TwelveHourTimeField(
        help_text="Earliest start: 12:01 AM. Include AM or PM."
    )
    end_time = TwelveHourTimeField(help_text=END_TIME_HELP)

    class Meta:
        model = ScheduledShift
        fields = [
            "employee",
            "day",
            "start_time",
            "end_time",
            "position",
            "manager_coverage",
        ]

    # Initialize a shift form with the canonical weekday choices.
    # Inputs: self: form; *args/**kwargs: standard ModelForm data, instance, and rendering options.
    # Output: Returns None; sets the day field choices from Availability.DAY_CHOICES.
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["day"].choices = Availability.DAY_CHOICES


class CoverageSlotForm(forms.ModelForm):
    start_time = TwelveHourTimeField(
        help_text="Earliest start: 12:01 AM. Include AM or PM."
    )
    end_time = TwelveHourTimeField(help_text=END_TIME_HELP)
    date = forms.DateField(widget=forms.DateInput(attrs={"type": "date"}))

    class Meta:
        model = CoverageSlot
        fields = ["date", "start_time", "end_time", "role", "required_count"]

    # Initialize a dated coverage form within an optional schedule week.
    # Inputs: self: form; *args/**kwargs: ModelForm options; schedule: optional WeeklySchedule.
    # Output: Returns None; attaches the schedule to the instance and initializes the date from the slot or week start.
    def __init__(self, *args, schedule=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.schedule = schedule
        if schedule:
            self.instance.schedule = schedule
            self.fields["date"].initial = (
                self.instance.shift_date if self.instance.pk else schedule.week_start
            )

    # Translate a selected coverage date to a weekday inside the chosen week.
    # Inputs: self: bound form with cleaned date and optional schedule context.
    # Output: Returns cleaned data; updates instance.day for valid dates or adds a date-field error for another week.
    def clean(self):
        data = super().clean()
        selected = data.get("date")
        if selected and self.schedule:
            offset = (selected - self.schedule.week_start).days
            if not 0 <= offset < 7:
                self.add_error("date", "Choose a date within the selected week.")
            else:
                self.instance.day = Availability.DAY_CHOICES[offset][0]
        return data


class StaffingTemplateForm(forms.ModelForm):
    start_time = TwelveHourTimeField(help_text="12:01 AM or later.")
    end_time = TwelveHourTimeField(help_text=END_TIME_HELP)

    class Meta:
        model = StaffingTemplateBlock
        fields = ["day", "start_time", "end_time", "role", "required_count"]
