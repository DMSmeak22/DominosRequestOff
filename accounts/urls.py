from django.urls import path
from django.contrib.auth import views as auth_views
from .views import availability_view, profile_view, signup_view, request_off_view

urlpatterns = [
    path('login/', auth_views.LoginView.as_view(), name='login'),
    path('logout/', auth_views.LogoutView.as_view(), name='logout'),
    path('signup/', signup_view, name='signup'),
    path('request-off/', request_off_view, name='request_off'),
    path('profile/', profile_view, name='profile'),
    path('availability/', availability_view, name='availability'),
]