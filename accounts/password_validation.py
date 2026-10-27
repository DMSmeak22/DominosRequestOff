"""Shared policy for every supported password-setting form and command."""

from functools import lru_cache
from pathlib import Path

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured, ValidationError
from django.db import transaction


class PasswordLengthValidator:
    # Enforce the shared password length policy without character-composition rules.
    # Inputs: self: validator; password: candidate string; user: optional User accepted for the validator interface but unused here.
    # Output: Returns None for 15-64 Unicode characters; raises ValidationError with code password_length otherwise.
    def validate(self, password, user=None):
        if not 15 <= len(password) <= 64:
            raise ValidationError(self.get_help_text(), code="password_length")

    # Describe the password length and character policy for forms and commands.
    # Inputs: self: validator; no additional arguments or user-specific state required.
    # Output: Returns a help string explaining the 15-64 character limit and allowance for spaces and unrestricted character types.
    def get_help_text(self):
        return "Your password must contain 15–64 characters. Spaces are allowed; no uppercase, number, or symbol is required."

    # Schedule account-lockout cleanup after a successful password change commits.
    # Inputs: self: validator; password: replacement value, unused here; user: optional User whose username identifies the throttle record.
    # Output: Returns None; registers a transaction.on_commit callback when user exists so cleanup runs after password locks are released.
    def password_changed(self, password, user=None):
        if user is not None:
            from .backends import reset_account_throttle

            # Password-reset transactions release their user lock first.
            username = user.get_username()
            # Clear the captured account throttle only after the current transaction commits.
            # Inputs: Callback takes no arguments; captures username and reset_account_throttle from password_changed.
            # Output: Callback returns None after resetting account counters; registration itself defers the write until commit.
            transaction.on_commit(lambda: reset_account_throttle(username))


# Read and cache whole blocked passwords while retaining meaningful spaces.
# Inputs: filename: UTF-8 file path; modified_ns/size: file metadata used only to invalidate the single-entry cache.
# Output: Returns a frozenset of nonempty case-folded lines with newline characters removed; file/decode errors propagate to the caller.
@lru_cache(maxsize=1)
def _read_blocklist(filename, modified_ns, size):
    # Preserve spaces and compare whole passwords, never individual words.
    with open(filename, encoding="utf-8") as source:
        return frozenset(
            line.rstrip("\r\n").casefold() for line in source if line.rstrip("\r\n")
        )


class PasswordBlocklistValidator:
    # Reject whole-password matches against the optional configured blocklist.
    # Inputs: self: validator; password: candidate string; user: optional unused User; reads PASSWORD_BLOCKLIST_PATH and file metadata.
    # Output: Returns None when disabled or allowed; raises ValidationError for a match or ImproperlyConfigured for an unreadable/invalid file.
    def validate(self, password, user=None):
        filename = settings.PASSWORD_BLOCKLIST_PATH
        if not filename:
            return
        try:
            file_path = Path(filename)
            stat = file_path.stat()
            blocked = _read_blocklist(
                str(file_path.resolve()), stat.st_mtime_ns, stat.st_size
            )
        except (OSError, UnicodeError) as error:
            raise ImproperlyConfigured(
                "The configured password blocklist must be a readable UTF-8 file."
            ) from error
        if password.casefold() in blocked:
            raise ValidationError(
                "This password is on the blocked-password list. Choose a different password or a longer passphrase.",
                code="password_blocked",
            )

    # Describe the blocklist restriction when a blocklist is configured.
    # Inputs: self: validator; reads PASSWORD_BLOCKLIST_PATH from Django settings.
    # Output: Returns the blocklist help string when enabled, otherwise an empty string.
    def get_help_text(self):
        return (
            "Passwords on the configured blocked-password list cannot be used."
            if settings.PASSWORD_BLOCKLIST_PATH
            else ""
        )
