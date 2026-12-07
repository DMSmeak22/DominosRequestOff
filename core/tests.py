from datetime import datetime, time, timedelta
from unittest.mock import patch

from django.contrib.auth.models import User
from django.db import connection
from django.test import RequestFactory, TestCase
from django.test.utils import CaptureQueriesContext
from django.utils import timezone

from availability.models import Availability
from scheduling.models import PublishedShift, WeeklySchedule
from timeoff.models import TimeOffRequest
from .views import dashboard


class DashboardTests(TestCase):
    # Prepare a manager, current published shift, and future personal request for dashboard checks.
    # Inputs: self: isolated DashboardTests case; uses Django local date and the automatic employee-profile signal.
    # Output: Returns None; stores user/profile/today/week/schedule and inserts one published shift and request.
    def setUp(self):
        self.user = User.objects.create(username="dashboard-manager")
        self.profile = self.user.employeeprofile
        self.profile.role = "gen_man"
        self.profile.save()
        self.today = timezone.localdate()
        self.week = self.today - timedelta(days=self.today.weekday())
        self.schedule = WeeklySchedule.objects.create(
            week_start=self.week, published=True, published_at=timezone.now()
        )
        PublishedShift.objects.create(
            schedule=self.schedule,
            employee=self.profile,
            day=Availability.DAY_CHOICES[self.today.weekday()][0],
            start_time=time(9),
            end_time=time(17),
            role="gen_man",
            position="insider",
        )
        TimeOffRequest.objects.create(
            employee=self.profile, date_requested=self.today + timedelta(days=7)
        )

    # Render a manager dashboard at 8 AM on the fixture's local date and enforce the query budget while retaining personal schedule details.
    # Inputs: self: isolated dashboard case with profile, published schedule/shift, and personal request fixtures.
    # Output: Returns None when checks pass; assertion failures or unexpected exceptions fail the test; fixture writes stay in the test database.
    def test_manager_dashboard_avoids_unused_queries_and_keeps_personal_shifts(self):
        request = RequestFactory().get("/dashboard/")
        request.user = self.user
        local_now = timezone.make_aware(
            datetime.combine(self.today, time(8)), timezone.get_current_timezone()
        )
        with patch("core.views.timezone.localdate", return_value=self.today), patch(
            "core.views.timezone.localtime", return_value=local_now
        ):
            with CaptureQueriesContext(connection) as queries:
                response = dashboard(request)
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"9:00 AM", response.content)
        self.assertIn(b"This week's schedule is posted.", response.content)
        self.assertLessEqual(len(queries), 5, [q["sql"] for q in queries])

    # Verify an Assistant Manager sees personal pending requests without a staff pending aggregate.
    # Inputs: self: isolated dashboard case with profile, published schedule/shift, and personal request fixtures.
    # Output: Returns None when checks pass; assertion failures or unexpected exceptions fail the test; fixture writes stay in the test database.
    def test_assistant_dashboard_keeps_own_requests_without_staff_pending_count(self):
        self.profile.role = "assistant_man"
        self.profile.save()
        self.client.force_login(self.user)
        response = self.client.get("/dashboard/")
        self.assertContains(response, "Pending")
        self.assertNotContains(response, " pending requests")
        self.assertNotIn("pending_requests", response.context["manager_stats"])

    # Check the General Manager dashboard retains the permitted staff pending-request count.
    # Inputs: self: isolated dashboard case with profile, published schedule/shift, and personal request fixtures.
    # Output: Returns None when checks pass; assertion failures or unexpected exceptions fail the test; fixture writes stay in the test database.
    def test_general_manager_dashboard_retains_staff_pending_count(self):
        self.client.force_login(self.user)
        response = self.client.get("/dashboard/")
        self.assertContains(response, "1 pending requests")

    # Verify employee navigation retains publication updates and the personal posted-schedule link.
    # Inputs: self: isolated dashboard case with profile, published schedule/shift, and personal request fixtures.
    # Output: Returns None when checks pass; assertion failures or unexpected exceptions fail the test; fixture writes stay in the test database.
    def test_employee_dashboard_retains_publication_updates_and_schedule_link(self):
        self.profile.role = "insider"
        self.profile.save()
        self.client.force_login(self.user)
        response = self.client.get("/dashboard/")
        self.assertContains(response, "Schedule updates")
        self.assertContains(response, "posted or updated")
        self.assertContains(response, "My Posted Schedule")
