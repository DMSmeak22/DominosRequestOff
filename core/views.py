from datetime import timedelta

from django.contrib.auth.decorators import login_required
from django.shortcuts import render
from django.utils import timezone

from core.time_utils import clock_seconds
from scheduling.models import PublishedShift, WeeklySchedule
from timeoff.models import TimeOffRequest


# Display the public application home page.
# Inputs: request: Django HttpRequest; no authenticated employee profile is required.
# Output: Returns the rendered core/home.html response.
def home(request):
    return render(request, "core/home.html")


# Prepare personal schedule/request updates and role-specific manager statistics.
# Inputs: request: authenticated HttpRequest with an EmployeeProfile; uses local date/time and published schedule data.
# Output: Returns dashboard HTML with upcoming shifts, recent requests, publications, and permitted staff counts.
@login_required
def dashboard(request):
    profile = request.user.employeeprofile
    today = timezone.localdate()
    week = today - timedelta(days=today.weekday())
    recent_requests = TimeOffRequest.objects.filter(employee=profile)[:5]
    current_schedule = WeeklySchedule.objects.filter(
        week_start=week, published=True
    ).first()
    shifts = PublishedShift.objects.filter(
        employee=profile, schedule__published=True, schedule__week_start__gte=week
    ).select_related("schedule")
    local_now = timezone.localtime()
    # Order the remaining published assignments chronologically for the dashboard.
    # Inputs: Sort-key callback takes s: PublishedShift with schedule/day/start_time; the expression filters against today/local_now.
    # Output: Callback returns (shift_date, start_time); the enclosing expression keeps at most the first five upcoming shifts.
    upcoming_shifts = sorted(
        (
            s
            for s in shifts
            if s.shift_date > today
            or (
                s.shift_date == today
                and clock_seconds(s.end_time, end=True)
                > clock_seconds(local_now.time())
            )
        ),
        key=lambda s: (s.shift_date, s.start_time),
    )[:5]
    publication_updates = WeeklySchedule.objects.filter(
        published=True, week_start__gte=week
    ).order_by("-published_at")[:4]
    manager_stats = None
    if profile.is_manager:
        manager_stats = {
            "employee_count": profile.__class__.objects.filter(
                user__is_active=True
            ).count()
        }
        if profile.is_general_manager:
            manager_stats["pending_requests"] = TimeOffRequest.objects.filter(
                status="pending"
            ).count()
    return render(
        request,
        "core/dashboard.html",
        {
            "profile": profile,
            "recent_requests": recent_requests,
            "current_schedule": current_schedule,
            "upcoming_shifts": upcoming_shifts,
            "manager_stats": manager_stats,
            "publication_updates": publication_updates,
        },
    )
