from datetime import timedelta

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST
from django.db import transaction
from django.core.exceptions import ValidationError

from accounts.decorators import general_manager_required, manager_required
from accounts.models import EmployeeProfile

from .forms import TimeOffRequestForm
from .models import TimeOffRequest


# Display personal requests and submit a new pending time-off request.
# Inputs: request: authenticated employee HttpRequest; POST contains request dates/times, reason, and acknowledgment.
# Output: Returns request-list/form HTML or a success redirect; locks the employee and validates before inserting.
@login_required
def request_off_view(request):
    profile = request.user.employeeprofile

    if request.method == "POST":
        form = TimeOffRequestForm(request.POST, employee=profile)
        if form.is_valid():
            request_off = form.save(commit=False)
            request_off.employee = profile
            request_off.status = "pending"
            try:
                with transaction.atomic():
                    EmployeeProfile.objects.select_for_update().get(pk=profile.pk)
                    request_off.full_clean()
                    request_off.save()
                messages.success(request, "Your request-off form was submitted.")
                return redirect("timeoff:list")
            except ValidationError as exc:
                form.add_error(None, "; ".join(exc.messages))
    else:
        form = TimeOffRequestForm(employee=profile)

    requests = TimeOffRequest.objects.filter(employee=profile).order_by("-submitted_at")
    return render(
        request, "timeoff/request_off.html", {"form": form, "requests": requests}
    )


# Display staff request decisions and General Manager review information.
# Inputs: request: authenticated manager HttpRequest; needs the actor EmployeeProfile and staff request records.
# Output: Returns review HTML; General Managers also receive pending requests, reasons, and approved-request shift conflicts.
@login_required
@manager_required
def manage_requests_view(request):
    profile = request.user.employeeprofile
    requests = TimeOffRequest.objects.select_related("employee", "employee__user")
    pending_requests = (
        requests.filter(status="pending")
        if profile.is_general_manager
        else requests.none()
    )
    processed_requests = requests.filter(status__in=["approved", "denied"])
    conflicts = []
    if profile.is_general_manager:
        from scheduling.models import ScheduledShift, PublishedShift

        for item in processed_requests.filter(status="approved"):
            for model, label in (
                (ScheduledShift, "Draft"),
                (PublishedShift, "Published"),
            ):
                for shift in model.objects.filter(
                    employee=item.employee,
                    schedule__week_start__gte=item.date_requested - timedelta(days=6),
                    schedule__week_start__lte=item.end_date or item.date_requested,
                ).select_related("schedule"):
                    if item.conflicts_with(
                        shift.shift_date, shift.start_time, shift.end_time
                    ):
                        conflicts.append(
                            {"label": label, "employee": item.employee, "shift": shift}
                        )
    return render(
        request,
        "timeoff/manage_requests.html",
        {
            "profile": profile,
            "show_request_reason": profile.is_general_manager,
            "can_review_requests": profile.is_general_manager,
            "pending_requests": pending_requests,
            "processed_requests": processed_requests,
            "approved_requests": processed_requests.filter(status="approved"),
            "denied_requests": processed_requests.filter(status="denied"),
            "conflicts": conflicts,
            "today": timezone.localdate(),
        },
    )


# Record a General Manager decision and review metadata on a time-off request.
# Inputs: request: General Manager POST with optional denial_reason; request_id: request primary key; status: approved or denied.
# Output: Returns a review-page redirect with messages; saves status/reviewer/time after validation under a row lock.
@login_required
@general_manager_required
@require_POST
@transaction.atomic
def update_request_status_view(request, request_id, status):
    request_off = get_object_or_404(
        TimeOffRequest.objects.select_for_update(), pk=request_id
    )
    if status not in {"approved", "denied"}:
        messages.error(request, "Invalid status update.")
        return redirect("timeoff:manage")

    request_off.status = status
    request_off.denial_reason = (
        request.POST.get("denial_reason", "").strip() if status == "denied" else ""
    )
    try:
        request_off.full_clean()
    except ValidationError as exc:
        messages.error(request, "; ".join(exc.messages))
        return redirect("timeoff:manage")
    request_off.reviewed_by = request.user
    request_off.reviewed_at = timezone.now()
    request_off.save(
        update_fields=["status", "denial_reason", "reviewed_by", "reviewed_at"]
    )
    messages.success(request, f"Request marked as {status}.")
    return redirect("timeoff:manage")
