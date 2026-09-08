"""Local clock intervals: a midnight end belongs to the end of its dated day."""
from datetime import time
from decimal import Decimal


MIDNIGHT = time(0)
EARLIEST_SHIFT_START = time(9, 30)
SCHEDULING_HOURS_ERROR = "Shifts must start at 9:30 AM or later and end by 12:00 AM (midnight at the end of the selected day)."
END_TIME_HELP = "Use AM or PM, for example 5:00 PM. An end of 12:00 AM means midnight at the end of this day."


def clock_seconds(value, *, end=False):
    if end and value == MIDNIGHT:
        return 86400
    return value.hour * 3600 + value.minute * 60 + value.second + Decimal(value.microsecond) / 1000000


def valid_interval(start, end):
    return start is not None and end is not None and clock_seconds(start) < clock_seconds(end, end=True)


def intervals_overlap(start, end, other_start, other_end):
    return clock_seconds(start) < clock_seconds(other_end, end=True) and clock_seconds(other_start) < clock_seconds(end, end=True)


def interval_contains(start, end, inner_start, inner_end):
    return (
        valid_interval(start, end) and valid_interval(inner_start, inner_end)
        and clock_seconds(start) <= clock_seconds(inner_start)
        and clock_seconds(end, end=True) >= clock_seconds(inner_end, end=True)
    )


def duration_hours(start, end):
    return (Decimal(clock_seconds(end, end=True)) - Decimal(clock_seconds(start))) / Decimal(3600)


def format_clock(value, *, end=False):
    label = value.strftime("%I:%M %p").lstrip("0")
    return label + " (midnight)" if end and value == MIDNIGHT else label
