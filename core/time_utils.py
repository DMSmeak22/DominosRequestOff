"""Local clock intervals: a midnight end belongs to the end of its dated day."""

from datetime import time
from decimal import Decimal

MIDNIGHT = time(0)
EARLIEST_SHIFT_START = time(0, 1)
SCHEDULING_HOURS_ERROR = "Shifts must start at 12:01 AM or later and end by 12:00 AM (midnight at the end of the selected day)."
END_TIME_HELP = "Use AM or PM, for example 5:00 PM. An end of 12:00 AM means midnight at the end of this day."


# Convert a local clock time to seconds since the start of its dated day.
# Inputs: value: datetime.time; end: treat midnight as the end boundary when True.
# Output: Returns seconds including microseconds; end=True maps midnight to integer 86400.
def clock_seconds(value, *, end=False):
    if end and value == MIDNIGHT:
        return 86400
    return (
        value.hour * 3600
        + value.minute * 60
        + value.second
        + Decimal(value.microsecond) / 1000000
    )


# Check that both clock endpoints exist and form a positive interval.
# Inputs: start/end: datetime.time or None; a midnight end represents the end of the day.
# Output: Returns a boolean; missing, equal, or reversed boundaries are invalid except the whole-day midnight pair.
def valid_interval(start, end):
    return (
        start is not None
        and end is not None
        and clock_seconds(start) < clock_seconds(end, end=True)
    )


# Test whether two local-clock intervals share any positive duration.
# Inputs: start/end and other_start/other_end: non-null datetime.time boundaries; midnight ends mean day end.
# Output: Returns a boolean; intervals that only touch at a boundary do not overlap.
def intervals_overlap(start, end, other_start, other_end):
    return clock_seconds(start) < clock_seconds(other_end, end=True) and clock_seconds(
        other_start
    ) < clock_seconds(end, end=True)


# Test whether a valid outer clock interval fully contains an inner one.
# Inputs: start/end: outer time boundaries; inner_start/inner_end: inner boundaries; any may be None.
# Output: Returns a boolean; invalid intervals return False, and shared endpoints are allowed.
def interval_contains(start, end, inner_start, inner_end):
    return (
        valid_interval(start, end)
        and valid_interval(inner_start, inner_end)
        and clock_seconds(start) <= clock_seconds(inner_start)
        and clock_seconds(end, end=True) >= clock_seconds(inner_end, end=True)
    )


# Calculate the duration of a local-clock interval in hours.
# Inputs: start/end: non-null datetime.time; callers validate ordering; midnight end means day end.
# Output: Returns Decimal wall-clock hours, including fractional seconds; does not apply date or DST adjustments.
def duration_hours(start, end):
    return (
        Decimal(clock_seconds(end, end=True)) - Decimal(clock_seconds(start))
    ) / Decimal(3600)


# Format a local clock time for explicit AM/PM display.
# Inputs: value: datetime.time; end: whether to annotate a midnight end.
# Output: Returns a time label without a leading zero, optionally followed by (midnight).
def format_clock(value, *, end=False):
    label = value.strftime("%I:%M %p").lstrip("0")
    return label + " (midnight)" if end and value == MIDNIGHT else label
