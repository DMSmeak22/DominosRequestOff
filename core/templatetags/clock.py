from django import template

from core.time_utils import format_clock

register = template.Library()


# Render an end time with the shared midnight-aware template formatting.
# Inputs: value: datetime.time or None supplied to the Django template filter.
# Output: Returns an AM/PM label with the midnight annotation, or an empty string for None.
@register.filter
def end_clock(value):
    return format_clock(value, end=True) if value is not None else ""
