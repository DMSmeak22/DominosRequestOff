from datetime import timedelta

from django.contrib.auth.decorators import login_required
from django.shortcuts import render
from django.utils import timezone

from availability.models import Availability
from core.time_utils import clock_seconds
from scheduling.models import PublishedShift, WeeklySchedule
from timeoff.models import TimeOffRequest


def home(request):
    return render(request, "core/home.html")


@login_required
def dashboard(request):
    profile = request.user.employeeprofile
    today = timezone.localdate()
    week = today - timedelta(days=today.weekday())
    recent_requests = TimeOffRequest.objects.filter(employee=profile)[:5]
    availability_items = list(Availability.objects.filter(employee=profile))
    day_order = {day: index for index, (day, _) in enumerate(Availability.DAY_CHOICES)}
    availability_items.sort(key=lambda item: day_order[item.day])
    current_schedule = WeeklySchedule.objects.filter(week_start=week, published=True).first()
    shifts = PublishedShift.objects.filter(employee=profile, schedule__published=True, schedule__week_start__gte=week).select_related("schedule")
    local_now = timezone.localtime()
    upcoming_shifts = sorted((s for s in shifts if s.shift_date > today or (s.shift_date == today and clock_seconds(s.end_time, end=True) > clock_seconds(local_now.time()))), key=lambda s: (s.shift_date, s.start_time))[:5]
    publication_updates = WeeklySchedule.objects.filter(published=True, week_start__gte=week).order_by("-published_at")[:4]
    manager_stats = None
    weeks = []
    if profile.is_manager:
        manager_stats = {"employee_count": profile.__class__.objects.filter(user__is_active=True).count(), "pending_requests": TimeOffRequest.objects.filter(status="pending").count(), "schedule_count": WeeklySchedule.objects.count()}
        for offset in range(4):
            start = week + timedelta(weeks=offset)
            schedule = WeeklySchedule.objects.filter(week_start=start).first()
            weeks.append({"start": start, "schedule": schedule})
    return render(request, "core/dashboard.html", {"profile": profile, "recent_requests": recent_requests, "availability_items": availability_items, "current_schedule": current_schedule, "upcoming_shifts": upcoming_shifts, "manager_stats": manager_stats, "weeks": weeks, "publication_updates": publication_updates})
