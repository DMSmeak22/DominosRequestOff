from django.shortcuts import render
from django.contrib.auth.decorators import login_required


def home(request):
    return render(request, 'core/home.html')


def user_is_manager(user):
    try:
        return user.employeeprofile.role in [
            'assistant_manager',
            'general_manager',
            'district_manager'
        ]
    except:
        return False


@login_required
def dashboard(request):
    is_manager = user_is_manager(request.user)

    return render(request, 'core/dashboard.html', {
        'is_manager': is_manager
    })
