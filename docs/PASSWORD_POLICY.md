# Password policy and sign-in protection

Updated October 25, 2026. The website uses password-only authentication. Its policy follows the requested password length and composition provisions of [NIST SP 800-63B-4, section 3.1.1.2](https://pages.nist.gov/800-63-4/sp800-63b.html#passwordver). The owner's supplied common-password list is bundled and enabled by default. This change does not establish full NIST conformance.

## Passwords

- New passwords require **15–64 Unicode characters**, inclusive. Spaces, lowercase-only, numeric-only, and Unicode passwords are permitted. Passwords are preserved and checked in full; no truncation or whitespace stripping is applied.
- There are no uppercase, digit, symbol, or username-similarity requirements. Password-manager autofill and paste remain available.
- The central validators apply to employee creation, personal changes, GM resets, Django admin user creation/password changes, `createsuperuser`, and `changepassword`.
- The project overrides `createsuperuser` to validate interactive and noninteractive passwords without a bypass option. Run it from a terminal. Passwords are entered using a hidden prompt. Direct ORM operations such as `User.objects.create_user()` and `set_password()` remain trusted internal APIs; they do not validate password policy automatically. New import/administrative scripts must call `validate_password()` before saving.
- No periodic password-expiration mechanism has been added. Time-clock credentials remain separate.

## Five-attempt account lockout

Five consecutive incorrect sign-in attempts lock the account for **15 minutes**, including attempts across different browsers, IP addresses, and the application/admin login pages. The fifth failure starts the lockout. A correct password cannot sign in during the lockout. Blocked requests do not extend it. After expiry, another incorrect attempt starts a new count at one.

A successful sign-in resets that account's incorrect-attempt counter to zero. A verified password replacement through GM reset, admin, personal password change, or `changepassword` clears the account's lockout after the password transaction commits. A password reset cannot reactivate an inactive account. Existing sessions are not terminated merely because another client triggers a lockout; password changes retain Django's session invalidation behavior.

Unknown usernames and inactive accounts receive the same generic sign-in failure as wrong passwords and locked accounts. General Managers must verify identity before using the existing password-reset workflow. Superuser reset permissions remain unchanged. Host operators can recover an inaccessible administrator through `manage.py changepassword USERNAME` and its hidden password prompts.

## Source throttling and storage

The authentication backend also limits each source IP to **30 failures per 15-minute window** across different accounts. Reaching the threshold blocks password logins from that source for 15 minutes from the threshold attempt. Correct logins do not erase source failures for other accounts. This higher source threshold accommodates employees sharing a store network. A password reset clears only the account lockout, not a source lockout.

Only the server-provided `REMOTE_ADDR` is trusted; arbitrary `X-Forwarded-For` headers are ignored. Behind a proxy, configure the hosting server to set the real client address securely. Otherwise the proxy's address is treated as one shared source. HTTPS proxy configuration alone does not establish a trusted client IP.

Counters and expiry timestamps persist in `accounts_loginthrottle` across application workers/restarts. Keys are HMACs of account identifiers or source addresses, not raw passwords, usernames, or IPs. Database writes serialize attempt checking and counting; SQLite uses `IMMEDIATE` transactions and a 20-second busy timeout. Password verification holds these locks, so test throughput before a high-volume deployment. Async authentication uses the same backend and protections. Lockout events are logged through `accounts.authentication`, without submitted credentials.

Migration `accounts.0013_loginthrottle` is required. Thresholds and durations are configured in `configFiles/settings.py`. Changing `DJANGO_SECRET_KEY` changes throttle keys; coordinate key rotation with authentication protection. Throttle records have no automatic retention cleanup; include their storage in operational monitoring.

## Bundled password blocklist

The owner supplied `100k-most-used-passwords-NCSC.txt` on October 25, 2026. An identical copy is stored at `accounts/data/100k-most-used-passwords-NCSC.txt`, outside public/static directories, and is the default `PASSWORD_BLOCKLIST_PATH`. It does not depend on the original Downloads file or require an environment variable.

The supplied file contains 99,840 lines, including 99,839 non-empty entries. Of those, 331 have lengths within 15–64 characters; the remaining entries are already ineligible under the length policy. Its SHA-256 is `c2e5696882c603b76bb67a47ee970897e5a76fc4c3f5547abe3d0ca340c576e0`.

To use a replacement list:

1. Provide a readable **UTF-8** text file, one complete password per line, outside publicly served/static directories.
2. Set `DJANGO_PASSWORD_BLOCKLIST_PATH` to its absolute path and restart the application so settings load the variable. Unset the variable to use the bundled list. An explicitly empty value disables the list and should only be used for deliberate development/test overrides.
3. Check a known blocked password through a password-setting form, then confirm a different passphrase is accepted.

The validator compares whole values case-insensitively and preserves spaces. Blank lines are ignored; comments and hashes are not special formats. Substrings and individual words in a longer passphrase are not rejected. Updated file contents are reloaded when the file modification time or size changes. A configured but missing, unreadable, or invalid UTF-8 file fails closed with a configuration error; restore the file to restore password-setting operations. Existing sign-in verification does not consult the list.

Employee creation, personal password changes, GM resets, Django admin creation/password changes, `createsuperuser`, and `changepassword` all use this check. No database migration or account reset is required to enable the list. Existing passwords are not changed automatically.

## Fresh test database

At the owner's explicit request, the repository's local test database was cleared for a fresh start after validation. All application records, users, profiles, saved schedules, requests, sessions, and throttle counters were removed. Schema/migrations and Django's generated permissions/content types remain. No account or default password was seeded.

Create your initial account from the repository root:

```sh
.venv/bin/python manage.py createsuperuser
```

Choose a 15–64-character password, start the development server, and sign in at `/admin/`. Set the automatically created employee profile's role to **General Manager** to access the application's manager features. Django superuser status and the application role are separate.
