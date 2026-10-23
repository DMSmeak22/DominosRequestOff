from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import User
from django.db import transaction

from .models import EmployeeProfile


class ClockFieldsMixin(forms.Form):
    clock_employee_id = forms.RegexField(r"\A[0-9]{4}\Z", required=False, label="Time-clock employee ID", help_text="Optional. Exactly four digits, including leading zeros.")
    clock_pin = forms.RegexField(r"\A[0-9]+\Z", required=False, max_length=128, widget=forms.PasswordInput(attrs={"autocomplete": "new-password", "inputmode": "numeric"}), label="Time-clock PIN", help_text="Digits only, up to 128 characters. Leave blank to keep the current PIN. Saved PINs cannot be viewed.")

    def save_clock_fields(self, profile):
        profile.clock_employee_id = self.cleaned_data.get("clock_employee_id", "")
        if self.cleaned_data.get("clock_pin"):
            profile.set_clock_pin(self.cleaned_data["clock_pin"])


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


class EmployeeAccountCreationForm(ClockFieldsMixin, UserCreationForm):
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
            "username": "Username",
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
            self.save_clock_fields(profile)
            profile.save()

        return user


class EmployeeAccountUpdateForm(ClockFieldsMixin, forms.ModelForm):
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
        self.actor = actor
        self.can_manage = bool(actor and actor.employeeprofile.is_general_manager)
        if not self.can_manage:
            for field in ("role", "is_active", "minimum_hours", "target_hours", "maximum_hours", "clock_employee_id", "clock_pin"):
                self.fields.pop(field)
        user = self.instance.user
        self.fields["first_name"].initial = user.first_name
        self.fields["last_name"].initial = user.last_name
        self.fields["email"].initial = user.email
        if self.can_manage:
            if user.is_active:
                # Deactivation uses the named, confirmed POST action.
                self.fields.pop("is_active")
            else:
                self.fields["is_active"].initial = False
                self.fields["is_active"].label = "Reactivate account"
            self.fields["clock_employee_id"].initial = self.instance.clock_employee_id

    def clean(self):
        data = super().clean()
        if self.can_manage and self.instance.user_id:
            user = self.instance.user
            losing_access = not data.get("is_active", user.is_active) or data.get("role") != "gen_man"
            if losing_access and user == self.actor:
                raise forms.ValidationError("You cannot deactivate or demote your own account.")
            if losing_access and self.instance.is_general_manager and not EmployeeProfile.objects.filter(role="gen_man", user__is_active=True).exclude(pk=self.instance.pk).exists():
                raise forms.ValidationError("Keep at least one active General Manager.")
            if not data.get("is_active", user.is_active) and user.is_superuser and not User.objects.filter(is_superuser=True, is_active=True).exclude(pk=user.pk).exists():
                raise forms.ValidationError("Keep at least one active superuser.")
        return data

    @transaction.atomic
    def save(self, commit=True):
        profile = super().save(commit=False)
        user = profile.user
        user.first_name = self.cleaned_data["first_name"]
        user.last_name = self.cleaned_data["last_name"]
        user.email = self.cleaned_data["email"]
        if self.can_manage:
            user.is_active = self.cleaned_data.get("is_active", user.is_active)
            self.save_clock_fields(profile)

        if commit:
            user.save()
            profile.save()

        return profile
