"""Database-backed account lockouts and source throttling for all password logins."""

import logging
from datetime import timedelta
from ipaddress import ip_address

from asgiref.sync import sync_to_async
from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.backends import ModelBackend
from django.db import transaction
from django.utils import timezone
from django.utils.crypto import salted_hmac
from django.views.decorators.debug import sensitive_variables

from .models import LoginThrottle

logger = logging.getLogger("accounts.authentication")


# Hash an account or source identifier for privacy-preserving throttle storage.
# Inputs: scope: throttle namespace; value: username or normalized source address; uses Django salted_hmac and SECRET_KEY.
# Output: Returns a SHA-256 HMAC hex string; does not store or return the plaintext identifier.
def throttle_key(scope, value):
    return salted_hmac(f"accounts.login.{scope}", value, algorithm="sha256").hexdigest()


# Clear an existing account login lockout after a password replacement.
# Inputs: username: account identifier used to derive the throttle key; requires the LoginThrottle table.
# Output: Returns None; resets failure/window/lock fields and logs a generic message if a row was updated.
def reset_account_throttle(username):
    updated = LoginThrottle.objects.filter(
        key=throttle_key("account", username)
    ).update(
        failed_attempts=0,
        locked_until=None,
        window_started_at=None,
    )
    if updated:
        logger.info("Account login lockout cleared after password replacement.")


class RateLimitedModelBackend(ModelBackend):
    # Authenticate credentials while enforcing shared account and source failure limits.
    # Inputs: self: backend; request: optional HttpRequest with REMOTE_ADDR/admin flag; username/password: credentials; **kwargs: alternate username field.
    # Output: Returns an eligible User or None; creates/locks throttle rows, expires windows, updates counters/lockouts, and logs lock events.
    @sensitive_variables("password")
    def authenticate(self, request, username=None, password=None, **kwargs):
        User = get_user_model()
        if username is None:
            username = kwargs.get(User.USERNAME_FIELD)
        if username is None or password is None:
            return None
        if len(username) > User._meta.get_field(User.USERNAME_FIELD).max_length:
            return None

        now = timezone.now()
        keys = {throttle_key("account", username): "account"}
        # Forwarding headers are untrusted. The hosting server must set REMOTE_ADDR.
        source = request.META.get("REMOTE_ADDR") if request is not None else None
        if source:
            try:
                source = str(ip_address(source))
            except ValueError:
                source = None
        if source:
            keys[throttle_key("source", source)] = "source"

        # Creation precedes the locking transaction to handle concurrent first use.
        for key, scope in keys.items():
            LoginThrottle.objects.get_or_create(
                key=key, defaults={"scope": scope, "updated_at": now}
            )

        with transaction.atomic():
            states = []
            for key in sorted(keys):
                # UPDATE takes a write lock even on SQLite (select_for_update is a no-op there).
                LoginThrottle.objects.filter(pk=key).update(updated_at=now)
                states.append(LoginThrottle.objects.get(pk=key))
            # Measure expiry after acquiring the locks, including any database wait.
            now = timezone.now()
            for state in states:
                if state.locked_until and state.locked_until <= now:
                    state.failed_attempts = 0
                    state.locked_until = None
                    state.window_started_at = None
                if (
                    state.scope == "source"
                    and not state.locked_until
                    and state.window_started_at
                    and now
                    >= state.window_started_at
                    + timedelta(seconds=settings.LOGIN_SOURCE_WINDOW_SECONDS)
                ):
                    state.failed_attempts = 0
                    state.locked_until = None
                    state.window_started_at = None
            if any(state.locked_until and state.locked_until > now for state in states):
                return None

            # Only newly compliant passwords are supported after the test-data reset.
            user = None
            if 15 <= len(password) <= 64:
                user = super().authenticate(
                    request, username=username, password=password, **kwargs
                )
            if (
                user is not None
                and getattr(request, "_login_requires_staff", False)
                and not user.is_staff
            ):
                user = None

            for state in states:
                if user is not None:
                    # A successful account login must not erase cross-account source failures.
                    if state.scope == "account":
                        state.failed_attempts = 0
                        state.window_started_at = None
                        state.locked_until = None
                else:
                    state.window_started_at = state.window_started_at or now
                    state.failed_attempts += 1
                    limit = (
                        settings.LOGIN_FAILURE_LIMIT
                        if state.scope == "account"
                        else settings.LOGIN_SOURCE_FAILURE_LIMIT
                    )
                    if state.failed_attempts >= limit:
                        state.locked_until = now + timedelta(
                            seconds=settings.LOGIN_LOCKOUT_SECONDS
                        )
                        logger.warning(
                            "Login %s locked after %s failed attempts; key=%s",
                            state.scope,
                            limit,
                            state.pk,
                        )
                state.save(
                    update_fields=[
                        "failed_attempts",
                        "window_started_at",
                        "locked_until",
                    ]
                )
            return user

    # Apply the same database-backed login restrictions to asynchronous authentication.
    # Inputs: self: backend; request: optional HttpRequest; username/password and **kwargs: credentials forwarded to authenticate.
    # Output: Returns User or None when awaited; runs synchronous authentication with thread-sensitive database access.
    async def aauthenticate(self, request, username=None, password=None, **kwargs):
        # ModelBackend's native async implementation would bypass the counters.
        return await sync_to_async(self.authenticate, thread_sensitive=True)(
            request, username=username, password=password, **kwargs
        )
