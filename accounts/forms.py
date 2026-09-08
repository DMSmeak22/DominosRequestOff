from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import User
from django.db import transaction

from .models import EmployeeProfile


class EmployeeProfileForm(forms.ModelForm):
    email = forms.EmailField(required=False)

    class Meta:
        model = EmployeeProfile
        fields = ["preferred_name", "phone_number", "email", "requested_hours"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["email"].initial = self.instance.user.email

    @transaction.atomic
    def save(self, commit=True):
        profile = super().save(commit=False)
        profile.user.email = self.cleaned_data["email"]
        if commit:
            profile.user.save(update_fields=["email"])
            profile.save()
        return profile


class EmployeeAccountCreationForm(UserCreationForm):
    role = forms.ChoiceField(choices=EmployeeProfile.ROLE_CHOICES)
    preferred_name = forms.CharField(max_length=50, required=False)
    phone_number = forms.CharField(max_length=15, required=False)
    first_name = forms.CharField(max_length=150, required=False)
    last_name = forms.CharField(max_length=150, required=False)
    email = forms.EmailField(required=False)

    class Meta:
        model = User
        fields = [
            "username",
            "first_name",
            "last_name",
            "email",
            "role",
            "preferred_name",
            "phone_number",
            "password1",
            "password2",
        ]
        labels = {
            "username": "Employee Number",
        }

    @transaction.atomic
    def save(self, commit=True):
        user = super().save(commit=False)
        user.first_name = self.cleaned_data["first_name"]
        user.last_name = self.cleaned_data["last_name"]
        user.email = self.cleaned_data["email"]
        user.is_active = True

        if commit:
            user.save()
            profile = user.employeeprofile
            profile.role = self.cleaned_data["role"]
            profile.preferred_name = self.cleaned_data["preferred_name"]
            profile.phone_number = self.cleaned_data["phone_number"]
            profile.save()

        return user


class EmployeeAccountUpdateForm(forms.ModelForm):
    first_name = forms.CharField(max_length=150, required=False)
    last_name = forms.CharField(max_length=150, required=False)
    email = forms.EmailField(required=False)
    is_active = forms.BooleanField(required=False)

    class Meta:
        model = EmployeeProfile
        fields = [
            "role",
            "preferred_name",
            "phone_number",
            "first_name",
            "last_name",
            "email",
            "is_active",
            "minimum_hours",
            "target_hours",
            "maximum_hours",
        ]

    def __init__(self, *args, actor=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.can_manage = bool(actor and actor.employeeprofile.is_general_manager)
        if not self.can_manage:
            for field in ("role", "is_active", "minimum_hours", "target_hours", "maximum_hours"):
                self.fields.pop(field)
        user = self.instance.user
        self.fields["first_name"].initial = user.first_name
        self.fields["last_name"].initial = user.last_name
        self.fields["email"].initial = user.email
        if self.can_manage:
            self.fields["is_active"].initial = user.is_active

    @transaction.atomic
    def save(self, commit=True):
        profile = super().save(commit=False)
        user = profile.user
        user.first_name = self.cleaned_data["first_name"]
        user.last_name = self.cleaned_data["last_name"]
        user.email = self.cleaned_data["email"]
        if self.can_manage:
            user.is_active = self.cleaned_data["is_active"]

        if commit:
            user.save()
            profile.save()

        return profile
