from django.contrib.auth import views as auth_views
from django.urls import path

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
    path("employees/", employee_management_view, name="employee_management"),
    path("employees/create/", create_employee_view, name="create_employee"),
    path("employees/<int:user_id>/edit/", edit_employee_view, name="edit_employee"),
]
