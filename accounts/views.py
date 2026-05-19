from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from .forms import CustomUserCreationForm, AvailabilityForm, EmployeeProfileForm, TimeOffRequestForm, EmployeeCreateForm, EmployeeEditForm
from .models import EmployeeProfile , Availability, ScheduledShift, TimeOffRequest
# Create your views here.

#manager checker for request off approval page
def is_manager(user):
    try:
        return user.employeeprofile.role in [
            'assistant_manager',
            'general_manager',
            'district_manager'
        ]
    except EmployeeProfile.DoesNotExist:
        return False
    
#manager view for request of page
@login_required
def manage_requests_view(request):
    if not is_manager(request.user):
        return redirect('dashboard')

    requests = TimeOffRequest.objects.all().order_by('-submitted_at')

    return render(request, 'accounts/manage_requests.html', {
        'requests': requests,
    })

#manager approve or deny requests
@login_required
def approve_request_view(request, request_id):
    if not is_manager(request.user):
        return redirect('dashboard')

    time_off_request = get_object_or_404(TimeOffRequest, id=request_id)
    time_off_request.status = 'approved'
    time_off_request.save()

    return redirect('manage_requests')


@login_required
def deny_request_view(request, request_id):
    if not is_manager(request.user):
        return redirect('dashboard')

    time_off_request = get_object_or_404(TimeOffRequest, id=request_id)
    time_off_request.status = 'denied'
    time_off_request.save()

    return redirect('manage_requests')

#the view for the signup page.
#post the user creation form, if valid, log the user in and redirect to the dashboard
def signup_view(request):
    if request.method == 'POST':
        form = CustomUserCreationForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            return redirect('dashboard')
    else:
        form = CustomUserCreationForm()

    return render(request, 'registration/signup.html', {'form': form})

#the view for the profile page, where employees can update their preferred name and phone number
@login_required
def profile_view(request):
    profile = get_object_or_404(EmployeeProfile, user=request.user)

    if request.method == 'POST':
        form = EmployeeProfileForm(request.POST, instance=profile)
        if form.is_valid():
            updated_profile = form.save(commit=False)
            updated_profile.first_login_completed = True
            updated_profile.save()
            return redirect('dashboard')
    else:
        form = EmployeeProfileForm(instance=profile)

    return render(request, 'accounts/profile.html', {
        'form': form,
        'profile': profile,
    })

#this is the availability view, where employees can update their availability for each day of the week. This is not currently linked to any urls or templates, but will be used in the future for the scheduling algorithm.
@login_required
def availability_view(request):
    profile, created = EmployeeProfile.objects.get_or_create(
        user=request.user,
        defaults={
            'employee_id': request.user.username,
            'role': 'insider',
        }
    )

    availability_records = []
    days = [
        'monday', 'tuesday', 'wednesday',
        'thursday', 'friday', 'saturday', 'sunday'
    ]

    for day in days:
        availability, created = Availability.objects.get_or_create(
            employee=profile,
            day=day,
            defaults={
                'is_available': False
            }
        )
        availability_records.append(availability)

    if request.method == 'POST':
        for availability in availability_records:
            prefix = availability.day
            form = AvailabilityForm(request.POST, instance=availability, prefix=prefix)
            if form.is_valid():
                form.save()
        return redirect('dashboard')

    forms = []
    for availability in availability_records:
        forms.append(
            AvailabilityForm(instance=availability, prefix=availability.day)
        )

    return render(request, 'accounts/availability.html', {
        'forms': forms,
    })

#view for the request off page
@login_required
def request_off_view(request):
    profile, created = EmployeeProfile.objects.get_or_create(
        user=request.user,
        defaults={
            'employee_id': request.user.username,
            'role': 'insider',
        }
    )

    if request.method == 'POST':
        form = TimeOffRequestForm(request.POST)
        if form.is_valid():
            request_off = form.save(commit=False)
            request_off.employee = profile
            request_off.status = 'pending'
            request_off.save()
            return redirect('request_off')
    else:
        form = TimeOffRequestForm()

    requests = TimeOffRequest.objects.filter(employee=profile).order_by('-submitted_at')

    return render(request, 'accounts/request_off.html', {
        'form': form,
        'requests': requests,
    })

#employee schedule page
@login_required
def schedule_view(request):
    profile = request.user.employeeprofile

    shifts = ScheduledShift.objects.filter(
        employee=profile,
        schedule__published=True
    ).order_by('schedule__week_start', 'day', 'start_time')

    return render(request, 'accounts/schedule.html', {
        'shifts': shifts
    })

#manager availability view
@login_required
def availability_overview_view(request):
    if not is_manager(request.user):
        return redirect('dashboard')

    employees = EmployeeProfile.objects.all().order_by('user__username')

    days = [
        'monday',
        'tuesday',
        'wednesday',
        'thursday',
        'friday',
        'saturday',
        'sunday',
    ]

    overview_data = []

    for employee in employees:
        employee_row = {
            'employee': employee,
            'availability': []
        }

        for day in days:
            availability = Availability.objects.filter(
                employee=employee,
                day=day
            ).first()

            employee_row['availability'].append({
                'day': day.title(),
                'record': availability
            })

        overview_data.append(employee_row)

    return render(request, 'accounts/availability_overview.html', {
        'overview_data': overview_data,
        'days': days,
    })

#manager view for employee management, where managers can see a list of all employees and their roles, and click on an employee to edit their profile. This is not currently linked to any urls or templates, but will be used in the future for the employee management page.
@login_required
def employee_management_view(request):
    if not is_manager(request.user):
        return redirect('dashboard')

    employees = EmployeeProfile.objects.all().order_by('user__username')

    return render(request, 'accounts/employee_management.html', {
        'employees': employees,
    })

#view for creating new employee accounts, allowing managers to input the employee number, first name, last name, temporary password, and role. This is not currently linked to any urls or templates, but will be used in the future for the employee management page.
@login_required
def create_employee_view(request):
    if not is_manager(request.user):
        return redirect('dashboard')

    if request.method == 'POST':
        form = EmployeeCreateForm(request.POST)

        if form.is_valid():
            employee_id = form.cleaned_data['employee_id']
            first_name = form.cleaned_data['first_name']
            last_name = form.cleaned_data['last_name']
            temporary_password = form.cleaned_data['temporary_password']
            role = form.cleaned_data['role']

            user = user.objects.create_user(
                username=employee_id,
                password=temporary_password,
                first_name=first_name,
                last_name=last_name,
            )

            profile = user.employeeprofile
            profile.employee_id = employee_id
            profile.role = role
            profile.save()

            return redirect('employee_management')
    else:
        form = EmployeeCreateForm()

    return render(request, 'accounts/create_employee.html', {
        'form': form,
    })

#view for editing employee accounts, allowing managers to update the employee's role, phone number, preferred name, and active status. This is not currently linked to any urls or templates, but will be used in the future for the employee management page.
@login_required
def edit_employee_view(request, employee_id):
    if not is_manager(request.user):
        return redirect('dashboard')

    profile = get_object_or_404(EmployeeProfile, id=employee_id)
    user = profile.user

    if request.method == 'POST':
        form = EmployeeEditForm(request.POST, instance=profile, user_instance=user)

        if form.is_valid():
            profile = form.save()
            user.is_active = form.cleaned_data['is_active']
            user.save()

            return redirect('employee_management')
    else:
        form = EmployeeEditForm(instance=profile, user_instance=user)

    return render(request, 'accounts/edit_employee.html', {
        'form': form,
        'profile': profile,
    })