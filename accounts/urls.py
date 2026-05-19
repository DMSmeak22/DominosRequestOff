from django.urls import path
from django.contrib.auth import views as auth_views
from .views import (availability_view, 
                    profile_view, 
                    signup_view, 
                    request_off_view, 
                    manage_requests_view, 
                    approve_request_view, 
                    deny_request_view, 
                    schedule_view, 
                    availability_overview_view, 
                    employee_management_view, 
                    create_employee_view, 
                    edit_employee_view
                    )

urlpatterns = [
    path('login/', auth_views.LoginView.as_view(), name='login'),
    path('logout/', auth_views.LogoutView.as_view(), name='logout'),
    path('signup/', signup_view, name='signup'),
    path('request-off/', request_off_view, name='request_off'),
    path('manage-requests/', manage_requests_view, name='manage_requests'),
    path('manage-requests/<int:request_id>/approve/', approve_request_view, name='approve_request'),
    path('manage-requests/<int:request_id>/deny/', deny_request_view, name='deny_request'),
    path('profile/', profile_view, name='profile'),
    path('availability/', availability_view, name='availability'),
    path('availability-overview/', availability_overview_view, name='availability_overview'),
    path('WeeklySchedule/', schedule_view, name='schedule'),
    path('employees/', employee_management_view, name='employee_management'),
    path('employees/create/', create_employee_view, name='create_employee'),
    path('employees/<int:employee_id>/edit/', edit_employee_view, name='edit_employee'),
]