from django import forms
from django.contrib.auth.models import User
from django.contrib.auth.forms import UserCreationForm
from .models import Availability, EmployeeProfile, TimeOffRequest


class CustomUserCreationForm(UserCreationForm):
    class Meta:
        model = User
        fields = ['username', 'password1', 'password2']
        labels = {
            'username': "Domino's Employee Number",
        }

class EmployeeProfileForm(forms.ModelForm):
    class Meta:
        model = EmployeeProfile
        fields = ['preferred_name', 'phone_number']

class AvailabilityForm(forms.ModelForm):
    class Meta:
        model = Availability
        fields = ['is_available', 'start_time', 'end_time']
        widgets = {
            'start_time': forms.TimeInput(attrs={'type': 'time'}),
            'end_time': forms.TimeInput(attrs={'type': 'time'}),
        }

#Request off form
class TimeOffRequestForm(forms.ModelForm):
    class Meta:
        model = TimeOffRequest
        fields = ['date_requested', 'reason']
        widgets = {
            'date_requested': forms.DateInput(attrs={'type': 'date'}),
            'reason': forms.Textarea(attrs={'rows': 4}),
        }

#Admin form to create new employee accounts
class EmployeeCreateForm(forms.Form):
    employee_id = forms.CharField(max_length=20, label="Employee Number")
    first_name = forms.CharField(max_length=50, required=False)
    last_name = forms.CharField(max_length=50, required=False)
    temporary_password = forms.CharField(widget=forms.PasswordInput)
    role = forms.ChoiceField(choices=EmployeeProfile.ROLE_CHOICES)


class EmployeeEditForm(forms.ModelForm):
    is_active = forms.BooleanField(required=False, label="Active Account")

    class Meta:
        model = EmployeeProfile
        fields = ['role', 'phone_number', 'preferred_name']

    def __init__(self, *args, **kwargs):
        self.user_instance = kwargs.pop('user_instance', None)
        super().__init__(*args, **kwargs)

        if self.user_instance:
            self.fields['is_active'].initial = self.user_instance.is_active