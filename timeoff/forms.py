from django import forms
from core.forms import TwelveHourTimeField
from core.time_utils import END_TIME_HELP

from .models import TimeOffRequest


class TimeOffRequestForm(forms.ModelForm):
    start_time = TwelveHourTimeField(
        required=False, help_text="For partial days, use AM or PM, for example 9:30 AM."
    )
    end_time = TwelveHourTimeField(required=False, help_text=END_TIME_HELP)
    acknowledgment = forms.BooleanField(
        label="I understand this is a request and approval is not guaranteed."
    )

    class Meta:
        model = TimeOffRequest
        fields = [
            "date_requested",
            "end_date",
            "full_day",
            "start_time",
            "end_time",
            "reason",
        ]
        labels = {
            "date_requested": "Start date",
            "end_date": "End date (leave blank for one day)",
            "full_day": "Full day off",
        }
        widgets = {
            "date_requested": forms.DateInput(attrs={"type": "date"}),
            "end_date": forms.DateInput(attrs={"type": "date"}),
            "reason": forms.Textarea(attrs={"rows": 4}),
        }

    # Initialize a request form with an optional employee for model validation.
    # Inputs: self: form; *args/**kwargs: ModelForm options; employee: optional EmployeeProfile.
    # Output: Returns None; stores the employee context and initializes the request fields.
    def __init__(self, *args, employee=None, **kwargs):
        self.employee = employee
        super().__init__(*args, **kwargs)

    # Attach employee context before Django validates the request model.
    # Inputs: self: bound form with instance and optional employee supplied during initialization.
    # Output: Returns cleaned data; assigns instance.employee if absent without saving the model.
    def clean(self):
        cleaned_data = super().clean()
        if self.instance.employee_id is None and self.employee is not None:
            self.instance.employee = self.employee
        return cleaned_data
