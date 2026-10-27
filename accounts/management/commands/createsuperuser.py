"""Create the project's Django User without password-validation bypasses."""

import getpass
import os

from django.contrib.auth.management.commands.createsuperuser import (
    Command as DjangoCommand,
)
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.management.base import CommandError
from django.db import transaction


class Command(DjangoCommand):
    # Create a Django superuser without interactive or environment-based password-validation bypasses.
    # Inputs: self: command with UserModel/stdin/stdout; *args: command arguments; **options: database, interactive, username, email, verbosity; noninteractive credentials use DJANGO_SUPERUSER_*.
    # Output: Returns None after atomic user creation; prompts as needed, validates passwords/email, writes status, or raises CommandError on invalid input/cancellation.
    def handle(self, *args, **options):
        database = options["database"]
        interactive = options["interactive"]
        username = options["username"]
        email = options["email"]
        try:
            if interactive:
                if not self.stdin.isatty():
                    raise CommandError(
                        "Run createsuperuser from a terminal, or supply --noinput and environment credentials."
                    )
                while True:
                    if username is None:
                        username = self.get_input_data(
                            self.username_field, "Username: "
                        )
                    error = self._validate_username(username, "username", database)
                    if not error:
                        break
                    self.stderr.write(error)
                    username = None
                field = self.UserModel._meta.get_field("email")
                while email is None:
                    email = self.get_input_data(field, "Email address: ")
                user = self.UserModel(username=username, email=email)
                self.stdout.write(
                    "Password must contain 15–64 characters. Spaces are allowed; no character types are required."
                )
                while True:
                    password = getpass.getpass("Password: ")
                    confirmation = getpass.getpass("Password (again): ")
                    if password != confirmation:
                        self.stderr.write("Passwords do not match. Please try again.")
                        continue
                    try:
                        validate_password(password, user)
                    except ValidationError as error:
                        self.stderr.write("\n".join(error.messages))
                    else:
                        break
            else:
                username = username or os.environ.get("DJANGO_SUPERUSER_USERNAME")
                email = (
                    email
                    if email is not None
                    else os.environ.get("DJANGO_SUPERUSER_EMAIL", "")
                )
                password = os.environ.get("DJANGO_SUPERUSER_PASSWORD")
                if not username or password is None:
                    raise CommandError(
                        "--noinput requires a username and DJANGO_SUPERUSER_PASSWORD."
                    )
                error = self._validate_username(username, "username", database)
                if error:
                    raise CommandError(error)
                user = self.UserModel(username=username, email=email)
                validate_password(password, user)
            email = self.UserModel._meta.get_field("email").clean(email, user)
            with transaction.atomic(using=database):
                self.UserModel._default_manager.db_manager(database).create_superuser(
                    username, email, password
                )
            if options["verbosity"] >= 1:
                self.stdout.write("Superuser created successfully.")
        except ValidationError as error:
            raise CommandError("; ".join(error.messages)) from error
        except (KeyboardInterrupt, EOFError) as error:
            raise CommandError("Superuser creation cancelled.") from error
