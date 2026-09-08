from functools import wraps

from django.contrib import messages
from django.shortcuts import redirect


def _deny(request):
    messages.error(request, "You do not have permission to view that page.")
    return redirect("dashboard")


def manager_required(view_func):
    @wraps(view_func)
    def _wrapped_view(request, *args, **kwargs):
        profile = getattr(request.user, "employeeprofile", None)
        if not request.user.is_authenticated or not profile or not profile.is_manager:
            return _deny(request)
        return view_func(request, *args, **kwargs)

    return _wrapped_view


def general_manager_required(view_func):
    @wraps(view_func)
    def _wrapped_view(request, *args, **kwargs):
        profile = getattr(request.user, "employeeprofile", None)
        if not request.user.is_authenticated or not profile or not profile.is_general_manager:
            return _deny(request)
        return view_func(request, *args, **kwargs)

    return _wrapped_view
