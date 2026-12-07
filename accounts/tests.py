from django.contrib.auth.models import User
from datetime import time, timedelta
import os
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from asgiref.sync import async_to_sync
from django.contrib.auth import aauthenticate, authenticate
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ImproperlyConfigured, ValidationError
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import Client, RequestFactory, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from availability.models import Availability
from scheduling.models import PublishedShift, ScheduledShift, WeeklySchedule
from timeoff.models import TimeOffRequest

from .backends import throttle_key
from .forms import (
    EmployeeAccountCreationForm,
    PolicyAdminPasswordChangeForm,
    PolicyAdminUserCreationForm,
    PolicyPasswordChangeForm,
    PolicySetPasswordForm,
)
from .models import EmployeeProfile, LoginThrottle


class CoverPositionTests(TestCase):
    def setUp(self):
        for name, role in (
            ("gm", "gen_man"),
            ("assistant", "assistant_man"),
            ("employee", "shift_lead"),
        ):
            user = User.objects.create_user(username=f"cover-{name}")
            profile = user.employeeprofile
            profile.role = role
            profile.save()
            setattr(self, name, user)
        self.edit_url = reverse("edit_employee", args=[self.employee.pk])
        self.client.force_login(self.gm)

    def edit_data(self, **values):
        return {
            "role": "shift_lead",
            "minimum_hours": 0,
            "target_hours": 20,
            "maximum_hours": 40,
            **values,
        }

    def test_gm_can_set_and_remove_cover_positions_without_changing_role(self):
        page = self.client.get(self.edit_url)
        self.assertContains(page, "Able to cover")
        self.assertContains(page, 'type="checkbox" name="able_to_cover" value="driver"')
        response = self.client.post(
            self.edit_url, self.edit_data(able_to_cover=["driver"])
        )
        self.assertRedirects(response, reverse("employee_management"))
        profile = EmployeeProfile.objects.get(user=self.employee)
        self.assertEqual(profile.role, "shift_lead")
        self.assertEqual(profile.able_to_cover, ["driver"])
        self.assertEqual(set(profile.qualified_positions), {"driver", "insider", "shift_lead"})
        self.assertFalse(profile.is_manager)
        page = self.client.get(self.edit_url)
        self.assertEqual(page.context["form"]["able_to_cover"].value(), ["driver"])
        self.assertEqual(self.client.post(self.edit_url, self.edit_data()).status_code, 302)
        profile.refresh_from_db()
        self.assertEqual(profile.able_to_cover, [])
        self.assertEqual(profile.qualified_positions, ["insider", "shift_lead"])

    def test_gm_can_configure_their_own_cover_positions(self):
        response = self.client.post(
            reverse("edit_employee", args=[self.gm.pk]),
            self.edit_data(role="gen_man", able_to_cover=["driver"]),
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(EmployeeProfile.objects.get(user=self.gm).able_to_cover, ["driver"])

    def test_creation_saves_multiple_cover_positions(self):
        response = self.client.post(
            reverse("create_employee"),
            {
                "username": "cover-new-driver",
                "role": "driver",
                "able_to_cover": ["insider", "shift_lead"],
                "password1": "Cedar-Quartz-739-River",
                "password2": "Cedar-Quartz-739-River",
            },
        )
        self.assertEqual(response.status_code, 302)
        profile = User.objects.get(username="cover-new-driver").employeeprofile
        self.assertEqual(profile.role, "driver")
        self.assertEqual(profile.able_to_cover, ["insider", "shift_lead"])

    def test_assistant_cannot_add_or_clear_cover_positions_with_forged_posts(self):
        self.client.force_login(self.assistant)
        self.assertNotContains(self.client.get(self.edit_url), 'name="able_to_cover"')
        for stored, submitted in (([], ["driver"]), (["driver"], [])):
            with self.subTest(stored=stored):
                EmployeeProfile.objects.filter(user=self.employee).update(able_to_cover=stored)
                response = self.client.post(
                    self.edit_url, self.edit_data(able_to_cover=submitted)
                )
                self.assertEqual(response.status_code, 302)
                self.assertEqual(
                    EmployeeProfile.objects.get(user=self.employee).able_to_cover, stored
                )

    def test_employee_cannot_change_own_cover_positions(self):
        self.client.force_login(self.employee)
        self.assertRedirects(self.client.get(self.edit_url), reverse("dashboard"))
        self.assertRedirects(
            self.client.post(self.edit_url, self.edit_data(able_to_cover=["driver"])),
            reverse("dashboard"),
        )
        response = self.client.post(
            reverse("profile"), {"requested_hours": 20, "able_to_cover": ["driver"]}
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(EmployeeProfile.objects.get(user=self.employee).able_to_cover, [])

    def test_unknown_positions_and_manager_roles_are_rejected(self):
        for value in ("unknown", "manager", "gen_man", "assistant_man"):
            with self.subTest(value=value):
                response = self.client.post(
                    self.edit_url, self.edit_data(able_to_cover=[value])
                )
                self.assertEqual(response.status_code, 200)
                self.assertIn("able_to_cover", response.context["form"].errors)
                self.assertEqual(EmployeeProfile.objects.get(user=self.employee).able_to_cover, [])


class PasswordRecoveryTests(TestCase):
    old_password = "Original-Cedar-739!Leaf"
    new_password = "Replacement-Quartz-826!Sky"

    # Create fictional role and administrator accounts once for the recovery tests.
    # Inputs: cls: test class; uses the isolated Django test database and automatic profile signal.
    # Output: Stores users and original credentials for permission and password-change assertions.
    @classmethod
    def setUpTestData(cls):
        for name, role in (
            ("general_manager", "gen_man"),
            ("assistant", "assistant_man"),
            ("employee", "insider"),
            ("other_manager", "gen_man"),
            ("administrator", "gen_man"),
        ):
            user = User.objects.create_user(
                username=name,
                password=cls.old_password,
                is_superuser=name == "administrator",
                is_staff=name == "administrator",
            )
            profile = user.employeeprofile
            profile.role = role
            profile.save(update_fields=["role"])
            setattr(cls, name, user)

    # Build a reset request for a chosen target with optional credential overrides.
    # Inputs: self: test case; target: User, default employee; passwords: optional form field values.
    # Output: Returns the POST response; mutations affect only the isolated test database.
    def reset_password(self, target=None, **passwords):
        data = {
            "new_password1": self.new_password,
            "new_password2": self.new_password,
            **passwords,
        }
        return self.client.post(
            reverse("reset_employee_password", args=[(target or self.employee).pk]),
            data,
        )

    # Check that signed-out users can navigate from login to a separate help page.
    # Inputs: self: test case with an anonymous client and configured account routes/templates.
    # Output: Asserts the help page directs users to their GM and returns them to login.
    def test_forgot_password_has_a_public_separate_help_page(self):
        login = self.client.get(reverse("login"))
        self.assertContains(login, f'href="{reverse("forgot_password")}"')
        self.assertContains(login, "Forgot password?")
        response = self.client.get(reverse("forgot_password"))
        self.assertTemplateUsed(response, "registration/forgot_password.html")
        self.assertContains(response, "must contact your General Manager (GM) for help")
        self.assertContains(response, f'href="{reverse("login")}"')
        self.assertNotContains(response, '<input type="password"')

    # Verify that only eligible management rows expose password-reset actions.
    # Inputs: self: test case with General Manager, protected administrator, and assistant accounts.
    # Output: Asserts reset/self-change links match server permissions and assistants receive no reset buttons.
    def test_management_buttons_follow_role_and_account_protections(self):
        self.client.force_login(self.general_manager)
        response = self.client.get(reverse("employee_management"))
        for user in (self.employee, self.assistant, self.other_manager):
            self.assertContains(
                response, f'href="{reverse("reset_employee_password", args=[user.pk])}"'
            )
        for user in (self.general_manager, self.administrator):
            self.assertNotContains(
                response, f'href="{reverse("reset_employee_password", args=[user.pk])}"'
            )
        self.assertContains(response, f'href="{reverse("password_change")}"')
        self.client.force_login(self.assistant)
        self.assertNotContains(
            self.client.get(reverse("employee_management")), "Reset Password"
        )

    # Ensure opening the reset form cannot change an employee password.
    # Inputs: self: test case; General Manager sends a GET for the employee reset form.
    # Output: Asserts no credential change, expected form fields, and non-cacheable response headers.
    def test_reset_get_displays_form_without_changing_password(self):
        self.client.force_login(self.general_manager)
        response = self.client.get(
            reverse("reset_employee_password", args=[self.employee.pk])
        )
        self.assertTemplateUsed(response, "accounts/reset_employee_password.html")
        self.assertContains(response, 'name="new_password1"')
        self.assertContains(response, 'name="new_password2"')
        self.assertContains(response, self.employee.username)
        self.assertIn("no-store", response.headers["Cache-Control"])
        self.employee.refresh_from_db()
        self.assertTrue(self.employee.check_password(self.old_password))

    # Exercise the full GM reset and employee login flow while preserving clock credentials.
    # Inputs: self: test case with an employee profile and the configured password validators/hashers.
    # Output: Asserts new login works, old login fails, passwords remain hashed, and the GM stays signed in.
    def test_general_manager_resets_password_and_employee_can_sign_in(self):
        profile = self.employee.employeeprofile
        profile.set_clock_pin("2468")
        profile.save(update_fields=["clock_pin_hash"])
        clock_hash = profile.clock_pin_hash
        self.client.force_login(self.general_manager)
        response = self.reset_password()
        self.assertRedirects(response, reverse("employee_management"))
        self.employee.refresh_from_db()
        self.assertTrue(self.employee.check_password(self.new_password))
        self.assertFalse(self.employee.check_password(self.old_password))
        self.assertNotEqual(self.employee.password, self.new_password)
        self.assertEqual(
            int(self.client.session["_auth_user_id"]), self.general_manager.pk
        )
        self.assertNotContains(
            self.client.get(reverse("employee_management")), self.new_password
        )
        profile.refresh_from_db()
        self.assertEqual(profile.clock_pin_hash, clock_hash)
        self.assertFalse(
            Client().login(username=self.employee.username, password=self.old_password)
        )
        self.assertTrue(
            Client().login(username=self.employee.username, password=self.new_password)
        )

    # Check password confirmation, strength, and target-user similarity validation.
    # Inputs: self: test case; submits invalid new-password pairs as an authorized GM.
    # Output: Asserts errors remain on the form, password values are not echoed, and the original hash is retained.
    def test_invalid_passwords_do_not_change_credentials(self):
        self.client.force_login(self.general_manager)
        original_hash = self.employee.password
        for first, second in (
            (self.new_password, "Different-Cedar-937!Leaf"),
            ("password", "password"),
            ("employee", "employee"),
            ("", ""),
        ):
            with self.subTest(first=first):
                response = self.reset_password(
                    new_password1=first, new_password2=second
                )
                self.assertEqual(response.status_code, 200)
                self.assertTrue(response.context["form"].errors)
                if first:
                    self.assertNotContains(response, f'value="{first}"')
                self.employee.refresh_from_db()
                self.assertEqual(self.employee.password, original_hash)

    # Confirm public clients cannot open or submit employee reset forms.
    # Inputs: self: anonymous test client and an existing employee target.
    # Output: Asserts login redirects and no password mutation for either method.
    def test_anonymous_reset_requests_require_login(self):
        url = reverse("reset_employee_password", args=[self.employee.pk])
        for method in ("get", "post"):
            with self.subTest(method=method):
                response = getattr(self.client, method)(url)
                self.assertRedirects(
                    response,
                    f'{reverse("login")}?next={url}',
                    fetch_redirect_response=False,
                )
        self.employee.refresh_from_db()
        self.assertTrue(self.employee.check_password(self.old_password))

    # Reject direct GET/POST attempts from employees and Assistant Managers.
    # Inputs: self: role test users; valid replacement credentials in forged POSTs.
    # Output: Asserts role-denial redirects and unchanged employee credentials.
    def test_non_general_managers_cannot_reset_passwords(self):
        url = reverse("reset_employee_password", args=[self.employee.pk])
        for actor in (self.employee, self.assistant):
            self.client.force_login(actor)
            for method in ("get", "post"):
                with self.subTest(actor=actor.username, method=method):
                    response = (
                        self.client.get(url)
                        if method == "get"
                        else self.reset_password()
                    )
                    self.assertRedirects(
                        response, reverse("dashboard"), fetch_redirect_response=False
                    )
        self.employee.refresh_from_db()
        self.assertTrue(self.employee.check_password(self.old_password))

    # Protect superuser targets even when a General Manager forges a reset request.
    # Inputs: self: non-superuser General Manager and protected administrator target.
    # Output: Asserts GET/POST return 403 and leave the administrator password unchanged.
    def test_general_manager_cannot_reset_superuser(self):
        self.client.force_login(self.general_manager)
        self.assertEqual(
            self.client.get(
                reverse("reset_employee_password", args=[self.administrator.pk])
            ).status_code,
            403,
        )
        self.assertEqual(self.reset_password(self.administrator).status_code, 403)
        self.administrator.refresh_from_db()
        self.assertTrue(self.administrator.check_password(self.old_password))

    # Permit an authorized superuser General Manager to recover another superuser.
    # Inputs: self: administrator actor; another manager target is marked superuser in the test database.
    # Output: Asserts the protected reset action is visible and a valid reset succeeds.
    def test_superuser_general_manager_can_reset_another_superuser(self):
        self.other_manager.is_superuser = True
        self.other_manager.save(update_fields=["is_superuser"])
        self.client.force_login(self.administrator)
        self.assertContains(
            self.client.get(reverse("employee_management")),
            f'href="{reverse("reset_employee_password", args=[self.other_manager.pk])}"',
        )
        self.assertRedirects(
            self.reset_password(self.other_manager), reverse("employee_management")
        )
        self.other_manager.refresh_from_db()
        self.assertTrue(self.other_manager.check_password(self.new_password))

    # Route self-service changes through the existing current-password workflow.
    # Inputs: self: General Manager requesting GET/POST against their own reset URL.
    # Output: Asserts redirects to Change Password and retains the original password and authenticated session.
    def test_general_manager_self_reset_uses_change_password(self):
        self.client.force_login(self.general_manager)
        self.assertRedirects(
            self.client.get(
                reverse("reset_employee_password", args=[self.general_manager.pk])
            ),
            reverse("password_change"),
        )
        self.assertRedirects(
            self.reset_password(self.general_manager), reverse("password_change")
        )
        self.general_manager.refresh_from_db()
        self.assertTrue(self.general_manager.check_password(self.old_password))

    # Ensure resetting credentials cannot enable an inactive login.
    # Inputs: self: authorized GM and an inactive employee target.
    # Output: Asserts inactive guidance, successful hash replacement, and unchanged inactive status/login denial.
    def test_reset_preserves_inactive_sign_in_status(self):
        self.employee.is_active = False
        self.employee.save(update_fields=["is_active"])
        self.client.force_login(self.general_manager)
        self.assertContains(
            self.client.get(
                reverse("reset_employee_password", args=[self.employee.pk])
            ),
            "will not change its sign-in status",
        )
        self.assertRedirects(self.reset_password(), reverse("employee_management"))
        self.employee.refresh_from_db()
        self.assertFalse(self.employee.is_active)
        self.assertTrue(self.employee.check_password(self.new_password))
        self.assertFalse(
            Client().login(username=self.employee.username, password=self.new_password)
        )

    # Require CSRF validation before any password write from the browser.
    # Inputs: self: GM-authenticated Client with CSRF checks enabled and no posted token.
    # Output: Asserts 403 rejection and unchanged employee credentials.
    def test_reset_requires_a_csrf_token(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.general_manager)
        response = client.post(
            reverse("reset_employee_password", args=[self.employee.pk]),
            {"new_password1": self.new_password, "new_password2": self.new_password},
        )
        self.assertEqual(response.status_code, 403)
        self.employee.refresh_from_db()
        self.assertTrue(self.employee.check_password(self.old_password))

    # Reject unsupported methods and unknown target IDs without credential changes.
    # Inputs: self: GM-authenticated client with PUT and unknown-user GET requests.
    # Output: Asserts HTTP 405/404 responses and retained original credentials.
    def test_reset_rejects_unsupported_methods_and_unknown_users(self):
        self.client.force_login(self.general_manager)
        self.assertEqual(
            self.client.put(
                reverse("reset_employee_password", args=[self.employee.pk])
            ).status_code,
            405,
        )
        self.assertEqual(
            self.client.get(
                reverse("reset_employee_password", args=[999999])
            ).status_code,
            404,
        )
        self.employee.refresh_from_db()
        self.assertTrue(self.employee.check_password(self.old_password))

    # Invalidate an employee's existing login after the GM replaces their password.
    # Inputs: self: separately authenticated employee client and GM reset client.
    # Output: Asserts the prior session must sign in again after the password hash changes.
    def test_reset_invalidates_the_employee_previous_session(self):
        employee_client = Client()
        employee_client.force_login(self.employee)
        self.client.force_login(self.general_manager)
        self.reset_password()
        response = employee_client.get(reverse("profile"))
        self.assertRedirects(
            response,
            f'{reverse("login")}?next={reverse("profile")}',
            fetch_redirect_response=False,
        )


class AccountDeletionTests(TestCase):
    # Create fictional accounts for deletion and removed-status-control regressions.
    # Inputs: cls: test class with an isolated Django database and automatic profile signal.
    # Output: Stores manager, assistant, employee, and protected administrator fixture accounts.
    @classmethod
    def setUpTestData(cls):
        for name, role in (
            ("manager", "gen_man"),
            ("assistant", "assistant_man"),
            ("employee", "insider"),
            ("administrator", "gen_man"),
        ):
            user = User.objects.create_user(
                username=f"delete-{name}",
                is_superuser=name == "administrator",
                is_staff=name == "administrator",
            )
            profile = user.employeeprofile
            profile.role = role
            profile.save(update_fields=["role"])
            setattr(cls, name, user)

    # Verify the removed endpoint cannot disable an account through GET or POST.
    # Inputs: self: GM-authenticated client; the old employee deactivation URL and confirmation data.
    # Output: Asserts 404 responses and preserves the login record and active status.
    def test_removed_deactivation_endpoint_returns_404(self):
        self.client.force_login(self.manager)
        url = f"/accounts/employees/{self.employee.pk}/deactivate/"
        for method in ("get", "post"):
            with self.subTest(method=method):
                response = getattr(self.client, method)(
                    url, {"confirmation": self.employee.username}
                )
                self.assertEqual(response.status_code, 404)
        self.employee.refresh_from_db()
        self.assertTrue(self.employee.is_active)

    # Check that the staff list exposes reset/delete actions without status-changing controls.
    # Inputs: self: manager client and employee fixture account.
    # Output: Asserts reset/delete links are present and deactivation/reactivation labels are absent.
    def test_management_has_reset_and_delete_without_deactivation(self):
        self.client.force_login(self.manager)
        response = self.client.get(reverse("employee_management"))
        self.assertContains(
            response,
            f'href="{reverse("reset_employee_password", args=[self.employee.pk])}"',
        )
        self.assertContains(
            response, f'href="{reverse("delete_employee", args=[self.employee.pk])}"'
        )
        self.assertNotContains(response, "Deactivate")
        self.assertNotContains(response, "Reactivate")

    # Ensure account edits cannot disable or enable users through forged status values.
    # Inputs: self: manager client; active/inactive employee; otherwise valid edit data with an extra is_active key.
    # Output: Asserts status fields are absent and valid contact edits preserve the original login status.
    def test_account_edit_ignores_forged_active_status(self):
        self.client.force_login(self.manager)
        url = reverse("edit_employee", args=[self.employee.pk])
        for active, submitted in ((True, ""), (False, "on")):
            with self.subTest(active=active):
                self.employee.is_active = active
                self.employee.save(update_fields=["is_active"])
                form_page = self.client.get(url)
                self.assertNotIn("is_active", form_page.context["form"].fields)
                response = self.client.post(
                    url,
                    {
                        "role": "insider",
                        "first_name": "Updated",
                        "last_name": "Employee",
                        "email": "employee@example.test",
                        "minimum_hours": 0,
                        "target_hours": 20,
                        "maximum_hours": 40,
                        "is_active": submitted,
                    },
                )
                self.assertRedirects(response, reverse("employee_management"))
                self.employee.refresh_from_db()
                self.assertEqual(self.employee.is_active, active)
                self.assertEqual(self.employee.first_name, "Updated")

    # Preserve the current-password-independent deletion confirmation and no-write GET behavior.
    # Inputs: self: manager client; target account and incorrect username confirmation.
    # Output: Asserts the delete page explains retained history and wrong confirmation does not remove the account.
    def test_delete_requires_exact_username_confirmation(self):
        self.client.force_login(self.manager)
        url = reverse("delete_employee", args=[self.employee.pk])
        response = self.client.get(url)
        self.assertContains(response, "This permanently deletes the login account")
        self.assertTrue(User.objects.filter(pk=self.employee.pk).exists())
        response = self.client.post(url, {"confirmation": "incorrect"})
        self.assertContains(
            response, "Type the account&#x27;s exact username to confirm."
        )
        self.assertTrue(User.objects.filter(pk=self.employee.pk).exists())

    # Exercise confirmed deletion while retaining availability, shifts, and request history.
    # Inputs: self: manager client; fictional employee with clock credentials and business records.
    # Output: Asserts User deletion, archived/detached profile, cleared credentials, retained history, and cleared review attribution.
    def test_confirmed_delete_preserves_employee_history(self):
        profile = self.employee.employeeprofile
        profile.clock_employee_id = "0123"
        profile.set_clock_pin("1234")
        profile.save()
        expected_name = profile.display_name
        day = timezone.localdate() + timedelta(days=7)
        schedule = WeeklySchedule.objects.create(
            week_start=day - timedelta(days=day.weekday())
        )
        availability = Availability.objects.create(employee=profile, day="monday")
        shift = ScheduledShift.objects.create(
            schedule=schedule,
            employee=profile,
            day="monday",
            start_time=time(9),
            end_time=time(17),
        )
        published = PublishedShift.objects.create(
            schedule=schedule,
            employee=profile,
            day="monday",
            start_time=time(9),
            end_time=time(17),
            role="insider",
        )
        request = TimeOffRequest.objects.create(
            employee=profile, date_requested=day, reviewed_by=self.employee
        )
        self.client.force_login(self.manager)
        response = self.client.post(
            reverse("delete_employee", args=[self.employee.pk]),
            {"confirmation": self.employee.username},
        )
        self.assertRedirects(response, reverse("employee_management"))
        self.assertFalse(User.objects.filter(pk=self.employee.pk).exists())
        profile.refresh_from_db()
        self.assertIsNone(profile.user_id)
        self.assertEqual(profile.archived_name, expected_name)
        self.assertEqual(profile.clock_employee_id, "")
        self.assertEqual(profile.clock_pin_hash, "")
        for record in (availability, shift, published, request):
            record.refresh_from_db()
            self.assertEqual(record.employee_id, profile.pk)
        self.assertIsNone(request.reviewed_by_id)

    # Retain server-side protections against self-removal and lower-privilege administrator removal.
    # Inputs: self: non-superuser GM client; own account and protected superuser targets.
    # Output: Asserts GET/POST deny both targets and preserve all affected users/profiles.
    def test_delete_preserves_self_and_superuser_protections(self):
        self.client.force_login(self.manager)
        for target in (self.manager, self.administrator):
            url = reverse("delete_employee", args=[target.pk])
            for method in ("get", "post"):
                with self.subTest(target=target.username, method=method):
                    response = getattr(self.client, method)(
                        url, {"confirmation": target.username}
                    )
                    self.assertEqual(response.status_code, 403)
            self.assertTrue(User.objects.filter(pk=target.pk).exists())
            self.assertTrue(EmployeeProfile.objects.filter(user=target).exists())

    # Reject account-removal attempts by employee and Assistant Manager clients.
    # Inputs: self: non-GM fixtures; exact confirmation for an ordinary target.
    # Output: Asserts permission redirects for GET/POST and retains the employee login.
    def test_only_general_managers_can_delete_accounts(self):
        url = reverse("delete_employee", args=[self.employee.pk])
        for actor in (self.employee, self.assistant):
            self.client.force_login(actor)
            for method in ("get", "post"):
                with self.subTest(actor=actor.username, method=method):
                    response = getattr(self.client, method)(
                        url, {"confirmation": self.employee.username}
                    )
                    self.assertRedirects(
                        response, reverse("dashboard"), fetch_redirect_response=False
                    )
        self.assertTrue(User.objects.filter(pk=self.employee.pk).exists())

    # Check that deletion remains protected by CSRF middleware.
    # Inputs: self: authenticated GM client with CSRF checking and an otherwise valid deletion request.
    # Output: Asserts a missing token returns 403 and preserves the target account.
    def test_delete_requires_a_csrf_token(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.manager)
        response = client.post(
            reverse("delete_employee", args=[self.employee.pk]),
            {"confirmation": self.employee.username},
        )
        self.assertEqual(response.status_code, 403)
        self.assertTrue(User.objects.filter(pk=self.employee.pk).exists())

    # Ensure role editing still protects the acting General Manager from self-demotion.
    # Inputs: self: manager client; otherwise valid profile fields with an Insider role.
    # Output: Asserts validation rejects the demotion and preserves the original manager role.
    def test_account_edit_still_rejects_self_demotion(self):
        self.client.force_login(self.manager)
        response = self.client.post(
            reverse("edit_employee", args=[self.manager.pk]),
            {
                "role": "insider",
                "minimum_hours": 0,
                "target_hours": 20,
                "maximum_hours": 40,
            },
        )
        self.assertContains(response, "You cannot demote your own account.")
        self.manager.employeeprofile.refresh_from_db()
        self.assertEqual(self.manager.employeeprofile.role, "gen_man")


@override_settings(PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"])
class PasswordPolicyTests(TestCase):
    password = "a quiet evening at home"

    # Create the user and compliant passphrase shared by password-policy tests.
    # Inputs: cls: isolated PasswordPolicyTests class with password and test-only hasher settings.
    # Output: Returns None; stores cls.user with an automatically created employee profile.
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user("policy-employee", password=cls.password)

    # Check the 15/64-character boundaries for letters, digits, spaces, accents, and emoji without composition requirements.
    # Inputs: self: isolated policy case with self.user/self.password, configured validators, and temporary settings/files or mocked prompts where needed.
    # Output: Returns None when checks pass; assertion failures or unexpected exceptions fail the test; fixture writes stay in the test database.
    @override_settings(PASSWORD_BLOCKLIST_PATH="")
    def test_length_boundaries_and_unrestricted_character_types(self):
        for value in (
            "a" * 15,
            "a" * 64,
            "123456789012345",
            "lowercase words only",
            " " * 15,
            "é" * 15,
            "🔑" * 15,
        ):
            with self.subTest(value=value):
                validate_password(value, self.user)
        for value in ("a" * 14, "a" * 65, "🔑" * 14, "🔑" * 65):
            with self.subTest(length=len(value)), self.assertRaises(ValidationError):
                validate_password(value, self.user)

    # Verify disabling the blocklist does not introduce common-password or username-similarity restrictions.
    # Inputs: self: isolated policy case with self.user/self.password, configured validators, and temporary settings/files or mocked prompts where needed.
    # Output: Returns None when checks pass; assertion failures or unexpected exceptions fail the test; fixture writes stay in the test database.
    def test_no_broad_username_similarity_rule_when_blocklist_disabled(self):
        with override_settings(PASSWORD_BLOCKLIST_PATH=""):
            validate_password("passwordpassword", self.user)
            validate_password(self.user.username * 2, self.user)

    # Verify whole-value case-insensitive blocklist matching, preserved spaces, substring allowance, and file-change reloads.
    # Inputs: self: isolated policy case with self.user/self.password, configured validators, and temporary settings/files or mocked prompts where needed.
    # Output: Returns None when checks pass; assertion failures or unexpected exceptions fail the test; fixture writes stay in the test database.
    def test_optional_blocklist_matches_entire_values_and_preserves_spaces(self):
        with TemporaryDirectory() as folder:
            filename = Path(folder) / "blocked.txt"
            filename.write_text(
                "passwordpassword\n  blocked with spaces  \n", encoding="utf-8"
            )
            with override_settings(PASSWORD_BLOCKLIST_PATH=str(filename)):
                for value in ("PASSWORDPASSWORD", "  blocked with spaces  "):
                    with self.subTest(value=value), self.assertRaisesMessage(
                        ValidationError, "blocked-password list"
                    ):
                        validate_password(value, self.user)
                validate_password("prefix passwordpassword suffix", self.user)
                validate_password("blocked with spaces", self.user)
                # A changed file is reloaded without a process restart.
                filename.write_text("another blocked password\n", encoding="utf-8")
                with self.assertRaises(ValidationError):
                    validate_password("another blocked password", self.user)
                validate_password("passwordpassword", self.user)

    # Check that a configured missing blocklist raises ImproperlyConfigured rather than silently accepting passwords.
    # Inputs: self: isolated policy case with self.user/self.password, configured validators, and temporary settings/files or mocked prompts where needed.
    # Output: Returns None when checks pass; assertion failures or unexpected exceptions fail the test; fixture writes stay in the test database.
    def test_configured_missing_blocklist_fails_closed(self):
        with TemporaryDirectory() as folder, override_settings(
            PASSWORD_BLOCKLIST_PATH=str(Path(folder) / "missing.txt")
        ):
            with self.assertRaises(ImproperlyConfigured):
                validate_password(self.password, self.user)

    # Compare length and unrestricted-character behavior across employee/admin creation, change, and reset forms.
    # Inputs: self: isolated policy case with self.user/self.password, configured validators, and temporary settings/files or mocked prompts where needed.
    # Output: Returns None when checks pass; assertion failures or unexpected exceptions fail the test; fixture writes stay in the test database.
    @override_settings(PASSWORD_BLOCKLIST_PATH="")
    def test_every_password_setting_form_enforces_length_and_no_composition(self):
        for password in (
            "x" * 14,
            "x" * 15,
            "123456789012345",
            "x" * 64,
            "x" * 65,
            "🔑" * 64,
        ):
            data = {
                "username": "new-employee",
                "role": "insider",
                "usable_password": "true",
                "password1": password,
                "password2": password,
                "new_password1": password,
                "new_password2": password,
                "old_password": self.password,
            }
            forms = [
                EmployeeAccountCreationForm(data),
                PolicyAdminUserCreationForm(data),
                PolicySetPasswordForm(self.user, data),
                PolicyPasswordChangeForm(self.user, data),
                PolicyAdminPasswordChangeForm(self.user, data),
            ]
            for form in forms:
                with self.subTest(form=type(form).__name__, password=password):
                    self.assertEqual(
                        form.is_valid(), 15 <= len(password) <= 64, form.errors
                    )

    # Verify self-service password changes retain surrounding spaces and the signed-in session.
    # Inputs: self: isolated policy case with self.user/self.password, configured validators, and temporary settings/files or mocked prompts where needed.
    # Output: Returns None when checks pass; assertion failures or unexpected exceptions fail the test; fixture writes stay in the test database.
    def test_change_password_preserves_spaces_and_session(self):
        self.client.force_login(self.user)
        replacement = "  my new quiet passphrase  "
        response = self.client.post(
            reverse("password_change"),
            {
                "old_password": self.password,
                "new_password1": replacement,
                "new_password2": replacement,
            },
        )
        self.assertRedirects(response, reverse("password_change_done"))
        self.assertEqual(int(self.client.session["_auth_user_id"]), self.user.pk)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(replacement))
        self.assertFalse(self.user.check_password(replacement.strip()))

    # Reject invalid environment-provided superuser passwords and accept a compliant unlisted numeric password.
    # Inputs: self: isolated policy case with self.user/self.password, configured validators, and temporary settings/files or mocked prompts where needed.
    # Output: Returns None when checks pass; assertion failures or unexpected exceptions fail the test; fixture writes stay in the test database.
    def test_superuser_noninteractive_cannot_skip_validation(self):
        for password in ("short", "x" * 65):
            with self.subTest(length=len(password)), patch.dict(
                os.environ, {"DJANGO_SUPERUSER_PASSWORD": password}
            ):
                with self.assertRaises(CommandError):
                    call_command(
                        "createsuperuser",
                        username="new-admin",
                        email="",
                        interactive=False,
                        stdout=StringIO(),
                    )
                self.assertFalse(User.objects.filter(username="new-admin").exists())
        with patch.dict(os.environ, {"DJANGO_SUPERUSER_PASSWORD": "940172630852479"}):
            call_command(
                "createsuperuser",
                username="new-admin",
                email="",
                interactive=False,
                stdout=StringIO(),
            )
        self.assertTrue(
            User.objects.get(username="new-admin").check_password("940172630852479")
        )

    # Check the bundled blocklist rejects matching valid-length passwords while allowing unlisted values and longer containing phrases.
    # Inputs: self: isolated policy case with self.user/self.password, configured validators, and temporary settings/files or mocked prompts where needed.
    # Output: Returns None when checks pass; assertion failures or unexpected exceptions fail the test; fixture writes stay in the test database.
    def test_ncsc_blocklist_rejects_listed_passwords_of_valid_length(self):
        for password in ("123456789012345", "PolniyPizdec0211", "POLNIYPIZDEC0211"):
            with self.subTest(password=password), self.assertRaises(
                ValidationError
            ) as rejected:
                validate_password(password, self.user)
            self.assertEqual(
                [error.code for error in rejected.exception.error_list],
                ["password_blocked"],
            )
        validate_password("a unique passphrase containing 123456789012345", self.user)
        validate_password("940172630852479", self.user)

    # Verify all supported password-setting forms and noninteractive superuser creation apply the configured blocklist.
    # Inputs: self: isolated policy case with self.user/self.password, configured validators, and temporary settings/files or mocked prompts where needed.
    # Output: Returns None when checks pass; assertion failures or unexpected exceptions fail the test; fixture writes stay in the test database.
    def test_ncsc_blocklist_protects_all_password_setting_forms_and_superuser_command(
        self,
    ):
        password = "123456789012345"
        data = {
            "username": "new-employee",
            "role": "insider",
            "usable_password": "true",
            "password1": password,
            "password2": password,
            "new_password1": password,
            "new_password2": password,
            "old_password": self.password,
        }
        forms = [
            EmployeeAccountCreationForm(data),
            PolicyAdminUserCreationForm(data),
            PolicySetPasswordForm(self.user, data),
            PolicyPasswordChangeForm(self.user, data),
            PolicyAdminPasswordChangeForm(self.user, data),
        ]
        for form in forms:
            with self.subTest(form=type(form).__name__):
                self.assertFalse(form.is_valid())
                self.assertIn(
                    "password_blocked",
                    [
                        error.code
                        for errors in form.errors.as_data().values()
                        for error in errors
                    ],
                )
        with patch.dict(
            os.environ, {"DJANGO_SUPERUSER_PASSWORD": password}
        ), self.assertRaisesMessage(CommandError, "blocked-password list"):
            call_command(
                "createsuperuser",
                username="blocked-admin",
                email="",
                interactive=False,
                stdout=StringIO(),
            )
        self.assertFalse(User.objects.filter(username="blocked-admin").exists())

    # Simulate terminal prompts to ensure invalid superuser passwords trigger another prompt without a validation bypass.
    # Inputs: self: isolated policy case with self.user/self.password, configured validators, and temporary settings/files or mocked prompts where needed.
    # Output: Returns None when checks pass; assertion failures or unexpected exceptions fail the test; fixture writes stay in the test database.
    def test_superuser_interactive_reprompts_without_a_bypass(self):
        terminal = StringIO()
        # Make the in-memory command input behave like an interactive terminal.
        # Inputs: Callback takes no arguments and requires no external state.
        # Output: Returns True so the test exercises interactive superuser prompts instead of the nonterminal rejection.
        terminal.isatty = lambda: True
        with patch(
            "accounts.management.commands.createsuperuser.getpass.getpass",
            side_effect=["short", "short", self.password, self.password],
        ):
            call_command(
                "createsuperuser",
                username="interactive-admin",
                email="",
                stdin=terminal,
                stdout=StringIO(),
                stderr=StringIO(),
            )
        self.assertTrue(
            User.objects.get(username="interactive-admin").check_password(self.password)
        )

    # Verify the password-change management command rejects short input and retains the original hash.
    # Inputs: self: isolated policy case with self.user/self.password, configured validators, and temporary settings/files or mocked prompts where needed.
    # Output: Returns None when checks pass; assertion failures or unexpected exceptions fail the test; fixture writes stay in the test database.
    def test_changepassword_command_rejects_bad_lengths(self):
        original = self.user.password
        with patch(
            "django.contrib.auth.management.commands.changepassword.Command._get_pass",
            return_value="short",
        ):
            with self.assertRaises(CommandError):
                call_command(
                    "changepassword",
                    self.user.username,
                    stdout=StringIO(),
                    stderr=StringIO(),
                )
        self.user.refresh_from_db()
        self.assertEqual(self.user.password, original)


@override_settings(PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"])
class LoginProtectionTests(TestCase):
    password = "a quiet evening at home"

    # Create employee and administrator accounts for shared login-throttle tests.
    # Inputs: cls: isolated LoginProtectionTests class with password and test-only hasher settings.
    # Output: Returns None; stores cls.user and cls.staff, with the administrator assigned the General Manager role.
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user("login-employee", password=cls.password)
        cls.staff = User.objects.create_superuser("login-admin", password=cls.password)
        cls.staff.employeeprofile.role = "gen_man"
        cls.staff.employeeprofile.save()

    # Read the account throttle state for a fixture username.
    # Inputs: self: login-protection case; username: optional login, default self.user.username; requires an existing throttle row.
    # Output: Returns the LoginThrottle row addressed by the account HMAC key; raises DoesNotExist if no attempt created it.
    def state(self, username=None):
        return LoginThrottle.objects.get(
            pk=throttle_key("account", username or self.user.username)
        )

    # Exercise the configured authentication backend with a chosen source address.
    # Inputs: self: login-protection case; password: candidate text; username: optional login defaulting to self.user; source: REMOTE_ADDR, default 192.0.2.1.
    # Output: Returns User or None from authenticate; creates or updates account/source counters in the isolated test database.
    def attempt(self, password="incorrect password", username=None, source="192.0.2.1"):
        request = RequestFactory().post("/accounts/login/", REMOTE_ADDR=source)
        return authenticate(
            request, username=username or self.user.username, password=password
        )

    # Verify five failures lock an account across source addresses and later attempts do not extend the active lock.
    # Inputs: self: isolated login case with employee/admin fixtures, state/attempt helpers, test clients, and mocked time/settings where needed.
    # Output: Returns None when checks pass; assertion failures or unexpected exceptions fail the test; fixture writes stay in the test database.
    def test_fifth_failure_locks_across_clients_and_ips_without_extending_lock(self):
        for index in range(5):
            self.assertIsNone(self.attempt(source=f"192.0.2.{index + 1}"))
        state = self.state()
        self.assertEqual(state.failed_attempts, 5)
        self.assertIsNotNone(state.locked_until)
        self.assertIsNone(self.attempt(self.password, source="198.51.100.1"))
        self.assertEqual(self.state().locked_until, state.locked_until)
        self.assertEqual(self.state().failed_attempts, 5)

    # Check a successful authentication clears account failures so later failures start a fresh count.
    # Inputs: self: isolated login case with employee/admin fixtures, state/attempt helpers, test clients, and mocked time/settings where needed.
    # Output: Returns None when checks pass; assertion failures or unexpected exceptions fail the test; fixture writes stay in the test database.
    def test_correct_login_resets_account_failures(self):
        for _ in range(4):
            self.attempt()
        self.assertEqual(self.attempt(self.password), self.user)
        self.assertEqual(self.state().failed_attempts, 0)
        for _ in range(4):
            self.attempt()
        self.assertEqual(self.state().failed_attempts, 4)
        self.assertIsNone(self.state().locked_until)
        self.assertEqual(self.attempt(self.password), self.user)
        self.assertEqual(self.state().failed_attempts, 0)

    # Verify another account successful login cannot clear the target account failure count.
    # Inputs: self: isolated login case with employee/admin fixtures, state/attempt helpers, test clients, and mocked time/settings where needed.
    # Output: Returns None when checks pass; assertion failures or unexpected exceptions fail the test; fixture writes stay in the test database.
    def test_other_accounts_success_does_not_reset_target(self):
        self.attempt()
        self.attempt(self.password, self.staff.username)
        self.assertEqual(self.state().failed_attempts, 1)

    # Advance the mocked clock past account lockout and verify a fresh failure count and subsequent valid login.
    # Inputs: self: isolated login case with employee/admin fixtures, state/attempt helpers, test clients, and mocked time/settings where needed.
    # Output: Returns None when checks pass; assertion failures or unexpected exceptions fail the test; fixture writes stay in the test database.
    def test_lock_expires_and_next_failure_starts_at_one(self):
        for _ in range(5):
            self.attempt()
        expiry = self.state().locked_until
        with patch(
            "accounts.backends.timezone.now", return_value=expiry + timedelta(seconds=1)
        ):
            self.assertIsNone(self.attempt())
        self.assertEqual(self.state().failed_attempts, 1)
        self.assertIsNone(self.state().locked_until)
        self.assertEqual(self.attempt(self.password), self.user)

    # Alternate site/admin login failures and confirm both entry points enforce the same account lock.
    # Inputs: self: isolated login case with employee/admin fixtures, state/attempt helpers, test clients, and mocked time/settings where needed.
    # Output: Returns None when checks pass; assertion failures or unexpected exceptions fail the test; fixture writes stay in the test database.
    def test_application_and_admin_login_share_the_limit(self):
        for index in range(5):
            url = reverse("login") if index % 2 else reverse("admin:login")
            response = Client().post(
                url, {"username": self.staff.username, "password": "incorrect password"}
            )
            self.assertContains(response, "Unable to sign in.")
        self.assertEqual(self.state(self.staff.username).failed_attempts, 5)
        for url in (reverse("login"), reverse("admin:login")):
            client = Client()
            response = client.post(
                url, {"username": self.staff.username, "password": self.password}
            )
            self.assertContains(response, "Unable to sign in.")
            self.assertNotIn("_auth_user_id", client.session)

    # Verify a valid login-page submission redirects to the dashboard and clears the account failure count.
    # Inputs: self: isolated login case with employee/admin fixtures, state/attempt helpers, test clients, and mocked time/settings where needed.
    # Output: Returns None when checks pass; assertion failures or unexpected exceptions fail the test; fixture writes stay in the test database.
    def test_successful_web_login_resets_failures(self):
        self.attempt()
        response = self.client.post(
            reverse("login"),
            {"username": self.user.username, "password": self.password},
        )
        self.assertRedirects(response, "/dashboard/")
        self.assertEqual(self.state().failed_attempts, 0)

    # Check an admin-site attempt by a nonstaff user is counted as a failure even with the correct password.
    # Inputs: self: isolated login case with employee/admin fixtures, state/attempt helpers, test clients, and mocked time/settings where needed.
    # Output: Returns None when checks pass; assertion failures or unexpected exceptions fail the test; fixture writes stay in the test database.
    def test_admin_rejecting_nonstaff_does_not_clear_failures(self):
        self.attempt()
        response = self.client.post(
            reverse("admin:login"),
            {"username": self.user.username, "password": self.password},
        )
        self.assertContains(response, "Unable to sign in.")
        self.assertEqual(self.state().failed_attempts, 2)

    # Compare public login errors for unknown and inactive accounts to avoid revealing account status.
    # Inputs: self: isolated login case with employee/admin fixtures, state/attempt helpers, test clients, and mocked time/settings where needed.
    # Output: Returns None when checks pass; assertion failures or unexpected exceptions fail the test; fixture writes stay in the test database.
    def test_unknown_and_inactive_accounts_use_the_same_error(self):
        self.user.is_active = False
        self.user.save()
        errors = []
        for username in (self.user.username, "nonexistent"):
            response = Client().post(
                reverse("login"), {"username": username, "password": self.password}
            )
            errors.append(response.context["form"].non_field_errors())
        self.assertEqual(errors[0], errors[1])

    # Verify source-level failures span usernames and an untrusted forwarding header cannot bypass the source lock.
    # Inputs: self: isolated login case with employee/admin fixtures, state/attempt helpers, test clients, and mocked time/settings where needed.
    # Output: Returns None when checks pass; assertion failures or unexpected exceptions fail the test; fixture writes stay in the test database.
    @override_settings(LOGIN_SOURCE_FAILURE_LIMIT=3)
    def test_source_throttles_cross_account_attacks_and_ignores_forwarding_headers(
        self,
    ):
        for index in range(3):
            self.attempt(username=f"unknown-{index}")
        request = RequestFactory().post(
            "/accounts/login/",
            REMOTE_ADDR="192.0.2.1",
            HTTP_X_FORWARDED_FOR="198.51.100.1",
        )
        self.assertIsNone(
            authenticate(request, username=self.user.username, password=self.password)
        )
        self.assertEqual(self.attempt(self.password, source="198.51.100.1"), self.user)

    # Check a successful account login leaves the source failure history intact.
    # Inputs: self: isolated login case with employee/admin fixtures, state/attempt helpers, test clients, and mocked time/settings where needed.
    # Output: Returns None when checks pass; assertion failures or unexpected exceptions fail the test; fixture writes stay in the test database.
    def test_success_does_not_clear_source_failures_for_other_accounts(self):
        self.attempt()
        self.attempt(self.password)
        source = LoginThrottle.objects.get(pk=throttle_key("source", "192.0.2.1"))
        self.assertEqual(source.failed_attempts, 1)

    # Advance mocked time to verify source-window expiry resets failures while a later active lock remains enforced.
    # Inputs: self: isolated login case with employee/admin fixtures, state/attempt helpers, test clients, and mocked time/settings where needed.
    # Output: Returns None when checks pass; assertion failures or unexpected exceptions fail the test; fixture writes stay in the test database.
    def test_source_window_resets_but_does_not_shorten_active_lockout(self):
        start = timezone.now()
        with patch("accounts.backends.timezone.now", return_value=start):
            self.attempt(username="unknown")
        with patch(
            "accounts.backends.timezone.now", return_value=start + timedelta(minutes=16)
        ):
            self.attempt(username="other-unknown")
        source = LoginThrottle.objects.get(pk=throttle_key("source", "192.0.2.1"))
        self.assertEqual(source.failed_attempts, 1)
        source.locked_until = start + timedelta(minutes=35)
        source.save()
        with patch(
            "accounts.backends.timezone.now", return_value=start + timedelta(minutes=32)
        ):
            self.assertIsNone(self.attempt(self.password))

    # Verify asynchronous authentication cannot bypass an account lock created by synchronous failures.
    # Inputs: self: isolated login case with employee/admin fixtures, state/attempt helpers, test clients, and mocked time/settings where needed.
    # Output: Returns None when checks pass; assertion failures or unexpected exceptions fail the test; fixture writes stay in the test database.
    def test_async_authentication_enforces_the_same_lockout(self):
        for _ in range(5):
            self.attempt()
        self.assertIsNone(
            async_to_sync(aauthenticate)(
                username=self.user.username, password=self.password
            )
        )

    # Execute password-reset commit callbacks and verify the account unlocks and accepts the replacement password.
    # Inputs: self: isolated login case with employee/admin fixtures, state/attempt helpers, test clients, and mocked time/settings where needed.
    # Output: Returns None when checks pass; assertion failures or unexpected exceptions fail the test; fixture writes stay in the test database.
    def test_gm_password_reset_clears_account_lockout_after_commit(self):
        for _ in range(5):
            self.attempt()
        self.client.force_login(self.staff)
        replacement = "another quiet evening"
        with self.captureOnCommitCallbacks(execute=True):
            response = self.client.post(
                reverse("reset_employee_password", args=[self.user.pk]),
                {
                    "new_password1": replacement,
                    "new_password2": replacement,
                },
            )
        self.assertRedirects(response, reverse("employee_management"))
        self.assertEqual(self.state().failed_attempts, 0)
        self.assertIsNone(self.state().locked_until)
        self.assertIsNotNone(self.attempt(replacement))

    # Inspect throttle records to ensure plaintext usernames, source addresses, and passwords are absent.
    # Inputs: self: isolated login case with employee/admin fixtures, state/attempt helpers, test clients, and mocked time/settings where needed.
    # Output: Returns None when checks pass; assertion failures or unexpected exceptions fail the test; fixture writes stay in the test database.
    def test_no_plaintext_usernames_ips_or_passwords_in_throttle_records(self):
        self.attempt()
        for state in LoginThrottle.objects.values():
            value = str(state)
            self.assertNotIn(self.user.username, value)
            self.assertNotIn("192.0.2.1", value)
            self.assertNotIn(self.password, value)

    # Check a login GET and a CSRF-rejected submission create no throttle counters.
    # Inputs: self: isolated login case with employee/admin fixtures, state/attempt helpers, test clients, and mocked time/settings where needed.
    # Output: Returns None when checks pass; assertion failures or unexpected exceptions fail the test; fixture writes stay in the test database.
    def test_get_and_csrf_rejection_do_not_consume_attempts(self):
        self.client.get(reverse("login"))
        client = Client(enforce_csrf_checks=True)
        response = client.post(
            reverse("login"),
            {"username": self.user.username, "password": self.password},
        )
        self.assertEqual(response.status_code, 403)
        self.assertEqual(LoginThrottle.objects.count(), 0)
