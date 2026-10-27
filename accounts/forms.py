from django import forms
from django.contrib.admin.forms import AdminAuthenticationForm
from django.contrib.auth.forms import (
    AdminPasswordChangeForm,
    AdminUserCreationForm,
    AuthenticationForm,
    PasswordChangeForm,
    SetPasswordForm,
    UserCreationForm,
)
from django.contrib.auth.models import User
from django.contrib.auth.password_validation import password_validators_help_text_html
from django.db import transaction

from .models import EmployeeProfile, POSITION_CHOICES

LOGIN_ERROR = "Unable to sign in. Check your username and password. After repeated failures, wait 15 minutes before trying again or contact your General Manager."


class PolicyAuthenticationForm(AuthenticationForm):
    error_messages = {**AuthenticationForm.error_messages, "invalid_login": LOGIN_ERROR}


class PolicyAdminAuthenticationForm(AdminAuthenticationForm):
    error_messages = {
        **AdminAuthenticationForm.error_messages,
        "invalid_login": LOGIN_ERROR,
    }

    # Mark admin login requests so nonstaff authentication failures retain their throttle counts.
    # Inputs: self: form; request: optional HttpRequest; *args/**kwargs: AdminAuthenticationForm data and initialization options.
    # Output: Returns None; sets request._login_requires_staff when present and initializes the inherited login form.
    def __init__(self, request=None, *args, **kwargs):
        if request is not None:
            request._login_requires_staff = True
        super().__init__(request, *args, **kwargs)


class PasswordFieldsMixin:
    # Apply shared password-field hints and autocomplete behavior to supported account forms.
    # Inputs: self: form using this mixin; *args/**kwargs: inherited form arguments; fields may include password1/2 or new_password1/2.
    # Output: Returns None; sets new-password autocomplete and current policy help text without adding browser length/composition restrictions.
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for name in ("password1", "password2", "new_password1", "new_password2"):
            if name in self.fields:
                # Browser length limits count UTF-16 units, unlike Unicode code points.
                # Enforce length on the server so 64 emoji work just like 64 letters.
                self.fields[name].widget.attrs["autocomplete"] = "new-password"
                if name in ("password1", "new_password1"):
                    self.fields[name].help_text = password_validators_help_text_html()


class PolicySetPasswordForm(PasswordFieldsMixin, SetPasswordForm):
    pass


class PolicyPasswordChangeForm(PasswordFieldsMixin, PasswordChangeForm):
    pass


class PolicyAdminUserCreationForm(PasswordFieldsMixin, AdminUserCreationForm):
    pass


class PolicyAdminPasswordChangeForm(PasswordFieldsMixin, AdminPasswordChangeForm):
    pass


class ClockFieldsMixin(forms.Form):
    clock_employee_id = forms.RegexField(
        r"\A[0-9]{4}\Z",
        required=False,
        label="Time-clock employee ID",
        help_text="Optional. Exactly four digits, including leading zeros.",
    )
    clock_pin = forms.RegexField(
        r"\A[0-9]+\Z",
        required=False,
        max_length=128,
        widget=forms.PasswordInput(
            attrs={"autocomplete": "new-password", "inputmode": "numeric"}
        ),
        label="Time-clock PIN",
        help_text="Digits only, up to 128 characters. Leave blank to keep the current PIN. Saved PINs cannot be viewed.",
    )

    # Copy validated clock credentials onto an employee profile.
    # Inputs: self: validated form with cleaned_data; profile: EmployeeProfile to update.
    # Output: Returns None; changes the clock ID and optionally hashes a new PIN in memory; does not save.
    def save_clock_fields(self, profile):
        profile.clock_employee_id = self.cleaned_data.get("clock_employee_id", "")
        if self.cleaned_data.get("clock_pin"):
            profile.set_clock_pin(self.cleaned_data["clock_pin"])


class CoverageFieldsMixin(forms.Form):
    able_to_cover = forms.MultipleChoiceField(
        choices=POSITION_CHOICES,
        required=False,
        widget=forms.CheckboxSelectMultiple,
        label="Able to cover",
        help_text=(
            "Select additional positions this employee can work. Primary-role "
            "qualifications are always included. Assign the position for each shift "
            "in Schedule Builder; coverage checks count that assignment."
        ),
    )


class EmployeeProfileForm(forms.ModelForm):
    email = forms.EmailField(required=False)

    class Meta:
        model = EmployeeProfile
        fields = ["preferred_name", "phone_number", "email", "requested_hours"]

    # Initialize the personal profile form with the linked email.
    # Inputs: self: form; *args and **kwargs: ModelForm options including an instance with a linked user.
    # Output: Returns None; initializes fields and sets the email initial value from the user.
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["email"].initial = self.instance.user.email

    # Apply personal profile and email edits in one transaction.
    # Inputs: self: validated form and linked profile/user; commit: whether to persist the changes.
    # Output: Returns the updated EmployeeProfile; commit=True saves both records, False changes them only in memory.
    @transaction.atomic
    def save(self, commit=True):
        profile = super().save(commit=False)
        profile.user.email = self.cleaned_data["email"]
        if commit:
            profile.user.save(update_fields=["email"])
            profile.save()
        return profile


class EmployeeAccountCreationForm(
    PasswordFieldsMixin, ClockFieldsMixin, CoverageFieldsMixin, UserCreationForm
):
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
            "able_to_cover",
            "preferred_name",
            "phone_number",
            "password1",
            "password2",
        ]
        labels = {
            "username": "Username",
        }

    # Create a user and configure the automatically created employee profile.
    # Inputs: self: validated creation form, including passwords, role, contact, and clock fields; commit: save flag.
    # Output: Returns the User; commit=True saves user/profile atomically, False returns the unsaved user only.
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
            profile.able_to_cover = self.cleaned_data["able_to_cover"]
            profile.preferred_name = self.cleaned_data["preferred_name"]
            profile.phone_number = self.cleaned_data["phone_number"]
            self.save_clock_fields(profile)
            profile.save()

        return user


class EmployeeAccountUpdateForm(ClockFieldsMixin, CoverageFieldsMixin, forms.ModelForm):
    first_name = forms.CharField(max_length=150, required=False)
    last_name = forms.CharField(max_length=150, required=False)
    email = forms.EmailField(required=False)

    class Meta:
        model = EmployeeProfile
        fields = [
            "role",
            "able_to_cover",
            "preferred_name",
            "phone_number",
            "first_name",
            "last_name",
            "email",
            "minimum_hours",
            "target_hours",
            "maximum_hours",
        ]

    # Configure account-edit fields according to the acting user permissions.
    # Inputs: self: form; *args/**kwargs: ModelForm options with a linked profile; actor: optional editing User.
    # Output: Returns None; removes restricted fields for non-General Managers and initializes account values.
    def __init__(self, *args, actor=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.actor = actor
        self.can_manage = bool(actor and actor.employeeprofile.is_general_manager)
        if not self.can_manage:
            for field in (
                "role",
                "able_to_cover",
                "minimum_hours",
                "target_hours",
                "maximum_hours",
                "clock_employee_id",
                "clock_pin",
            ):
                self.fields.pop(field)
        user = self.instance.user
        self.fields["first_name"].initial = user.first_name
        self.fields["last_name"].initial = user.last_name
        self.fields["email"].initial = user.email
        if self.can_manage:
            self.fields["clock_employee_id"].initial = self.instance.clock_employee_id

    # Protect the acting account and the final active administrators.
    # Inputs: self: bound form with actor, can_manage, instance, and submitted account/role fields.
    # Output: Returns cleaned data; raises ValidationError for self-demotion or loss of the last active General Manager.
    def clean(self):
        data = super().clean()
        if self.can_manage and self.instance.user_id:
            user = self.instance.user
            losing_access = data.get("role") != "gen_man"
            if losing_access and user == self.actor:
                raise forms.ValidationError("You cannot demote your own account.")
            if (
                losing_access
                and self.instance.is_general_manager
                and not EmployeeProfile.objects.filter(
                    role="gen_man", user__is_active=True
                )
                .exclude(pk=self.instance.pk)
                .exists()
            ):
                raise forms.ValidationError("Keep at least one active General Manager.")
        return data

    # Apply validated account and employee-profile updates atomically.
    # Inputs: self: validated form with linked user/profile and permission flags; commit: save flag.
    # Output: Returns the EmployeeProfile; commit=True persists both records; privileged edits require can_manage.
    @transaction.atomic
    def save(self, commit=True):
        profile = super().save(commit=False)
        user = profile.user
        user.first_name = self.cleaned_data["first_name"]
        user.last_name = self.cleaned_data["last_name"]
        user.email = self.cleaned_data["email"]
        if self.can_manage:
            self.save_clock_fields(profile)

        if commit:
            user.save()
            profile.save()

        return profile
