from django import forms


class TwelveHourTimeField(forms.TimeField):
    """Explicit AM/PM display, independent of a device's native clock setting."""

    def __init__(self, **kwargs):
        # Keep accepting existing 24-hour submissions; always display AM/PM.
        kwargs.setdefault("input_formats", ["%I:%M %p", "%I:%M%p", "%H:%M", "%H:%M:%S"])
        kwargs.setdefault("widget", forms.TimeInput(format="%I:%M %p", attrs={
            "type": "text", "placeholder": "9:30 AM", "autocomplete": "off",
        }))
        kwargs.setdefault("error_messages", {"invalid": "Enter a time with AM or PM, such as 9:30 AM or 12:00 AM."})
        super().__init__(**kwargs)
