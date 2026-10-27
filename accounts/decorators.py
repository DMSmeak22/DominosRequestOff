from functools import wraps

from django.contrib import messages
from django.shortcuts import redirect


# Reject access to a restricted page.
# Inputs: request: Django HttpRequest with message middleware enabled.
# Output: Returns a dashboard redirect and adds a permission error message.
def _deny(request):
    messages.error(request, "You do not have permission to view that page.")
    return redirect("dashboard")


# Restrict a view to authenticated Assistant or General Managers.
# Inputs: view_func: Django view callable; requests need a user and an EmployeeProfile.
# Output: Returns a wrapped view that either calls view_func or redirects through _deny.
def manager_required(view_func):
    # Check manager access before invoking the enclosed view.
    # Inputs: request: HttpRequest; *args and **kwargs: route arguments; uses the enclosing view_func.
    # Output: Returns the original view response for managers, otherwise an error-message redirect.
    @wraps(view_func)
    def _wrapped_view(request, *args, **kwargs):
        profile = getattr(request.user, "employeeprofile", None)
        if not request.user.is_authenticated or not profile or not profile.is_manager:
            return _deny(request)
        return view_func(request, *args, **kwargs)

    return _wrapped_view


# Restrict a view to authenticated General Managers.
# Inputs: view_func: Django view callable; requests need a user and an EmployeeProfile.
# Output: Returns a wrapped view that either calls view_func or redirects through _deny.
def general_manager_required(view_func):
    # Check General Manager access before invoking the enclosed view.
    # Inputs: request: HttpRequest; *args and **kwargs: route arguments; uses the enclosing view_func.
    # Output: Returns the original view response for General Managers, otherwise an error-message redirect.
    @wraps(view_func)
    def _wrapped_view(request, *args, **kwargs):
        profile = getattr(request.user, "employeeprofile", None)
        if (
            not request.user.is_authenticated
            or not profile
            or not profile.is_general_manager
        ):
            return _deny(request)
        return view_func(request, *args, **kwargs)

    return _wrapped_view
