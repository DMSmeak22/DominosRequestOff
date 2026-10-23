from django.contrib.auth import views as auth_views
from django.urls import path
from django.urls import reverse_lazy
from .views import account_action_view

from .views import (
    create_employee_view,
    edit_employee_view,
    employee_management_view,
    profile_view,
)

urlpatterns = [
    path("login/", auth_views.LoginView.as_view(), name="login"),
    path("logout/", auth_views.LogoutView.as_view(), name="logout"),
    path("profile/", profile_view, name="profile"),
    path("password/change/", auth_views.PasswordChangeView.as_view(template_name="registration/password_change_form.html", success_url=reverse_lazy("password_change_done")), name="password_change"),
    path("password/changed/", auth_views.PasswordChangeDoneView.as_view(template_name="registration/password_change_done.html"), name="password_change_done"),
    path("employees/", employee_management_view, name="employee_management"),
    path("employees/create/", create_employee_view, name="create_employee"),
    path("employees/<int:user_id>/edit/", edit_employee_view, name="edit_employee"),
    path("employees/<int:user_id>/<str:action>/", account_action_view, name="account_action"),
]
