from django import template

from core.time_utils import format_clock

register = template.Library()


@register.filter
def end_clock(value):
    return format_clock(value, end=True) if value is not None else ""
