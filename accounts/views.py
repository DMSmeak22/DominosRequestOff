from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from .forms import CustomUserCreationForm, AvailabilityForm, EmployeeProfileForm, TimeOffRequestForm
from .models import EmployeeProfile , Availability, TimeOffRequest
# Create your views here.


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
            'role': 'employee',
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
            'role': 'employee',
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