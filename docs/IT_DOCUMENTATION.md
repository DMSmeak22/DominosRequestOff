# IT documentation

Domino's Employee Availability and Schedule Builder

Updated October 25, 2026 for password recovery, deletion-only account removal, and current verification evidence.

This handbook covers installation, operation, account recovery, diagnosis, data protection, and software changes. It describes the current repository, not a verified public deployment. Named support contacts, the hosting provider, service commands, backup retention, and recovery targets still need to be assigned by the project/store owner.

Use [USER_DOCUMENTATION.md](USER_DOCUMENTATION.md) for employee and manager instructions. See [DELIVERY.md](DELIVERY.md) for deployment context, [BROWSER_ACCEPTANCE.md](BROWSER_ACCEPTANCE.md) for the manual walkthrough, and [IMPLEMENTATION_STATUS.md](IMPLEMENTATION_STATUS.md) for implementation history. Older test totals in historical reports are not evidence of current coverage.

## Contents

- [Ownership and incident intake](#ownership-and-incident-intake)
- [Architecture and source map](#architecture-and-source-map)
- [Local installation](#local-installation)
- [Configuration reference](#configuration-reference)
- [Account administration and recovery](#account-administration-and-recovery)
- [Database operations and recovery](#database-operations-and-recovery)
- [Troubleshooting](#troubleshooting)
- [Fixing bugs and verifying changes](#fixing-bugs-and-verifying-changes)
- [Production preparation and release](#production-preparation-and-release)
- [Routine maintenance and known limits](#routine-maintenance-and-known-limits)

## Ownership and incident intake

The General Manager owns employee-account requests, role approvals, scheduling decisions, and time-off decisions. The IT maintainer owns code, configuration, diagnosis, and controlled recovery. An authorized Django administrator handles administrative recovery; application General Manager privileges do not automatically grant Django admin access.

Before rollout, record the site URL, primary/backup General Manager contacts, IT support channel, hosting administrator, repository/release location, database path, backup location/retention, maintenance windows, and acceptable recovery time/data loss. Store credentials and recovery secrets in the approved secret-management location, separate from these guides.

An incident report should include the time and time zone, affected users/roles, URL or route, selected week/date, reproduction steps, exact error, expected/actual outcome, browser/device, relevant sanitized server traceback, and recent code/configuration changes. Note whether data was saved or published before the failure. Avoid collecting passwords, PINs, session cookies, full database exports, or unrelated employee/request information in a ticket.

For an outage or suspected data/privacy problem, preserve relevant logs and the affected database state, coordinate with the General Manager, and restrict further affected writes when necessary. Use the store's agreed scheduling fallback. Keep the report open until recovery and the user-visible result have been verified.

## Architecture and source map

The application uses Django **6.0.4**, Python **3.12 or newer**, SQLite, Django templates, plain JavaScript/CSS, and ReportLab PDF generation. Runtime packages are pinned in [requirements.txt](../requirements.txt); PDF test dependencies are in [requirements-dev.txt](../requirements-dev.txt). No frontend compilation or Node installation is needed to run the website.

Requests flow through URL routing, Django authentication/CSRF middleware, view permission decorators, forms/models/services, and template rendering. The browser editor performs preview checks, then submits shift JSON. Server validation remains authoritative.

| Location | Responsibility and useful starting points |
| --- | --- |
| `manage.py` | Django management-command entry point; defaults to `configFiles.settings`. |
| `configFiles/settings.py`, `production.py` | Local defaults, database/time zone, installed apps, and opt-in HTTPS production settings. |
| `configFiles/urls.py`, app `urls.py` files | Root routing and named routes. |
| `accounts/models.py`, `forms.py`, `views.py` | Profile/role rules, contact/clock forms, account lifecycle guards, public password-help page, and GM password resets using Django SetPasswordForm. |
| `accounts/decorators.py`, `signals.py`, `admin.py` | Manager authorization, automatic profile creation on new User saves, and restricted profile admin. |
| `availability/` | Weekday availability model/forms, atomic seven-day saves, and active-staff overview. |
| `timeoff/` | Inclusive date-range requests, overlap checks, review decisions/reasons, and approved-request shift conflicts. |
| `scheduling/models.py` | Draft conflicts, manual overrides, coverage qualifications, publication model, and time validation. |
| `scheduling/services.py` | Revision updates, coverage/hour reports, staffing-template application, generation, publication. |
| `scheduling/views.py` | Week parsing, structured shift saves/previews, revision checks, builder actions, and PDF access scope. |
| `scheduling/pdf.py` | Published schedule PDF construction from the already authorized rows. |
| `core/time_utils.py`, `forms.py`, `templatetags/clock.py` | Shared midnight-aware interval math, AM/PM inputs, and end-time formatting. |
| `core/views.py` | Dashboard queries, upcoming published shifts, and role-specific counts. |
| `templates/` | Server-rendered pages, form errors, permissions-based controls, editor data/DOM contract. |
| `static/scheduling/editor-model.js` | Time parsing, snapping, duration math, and preview conflicts. |
| `static/scheduling/editor.js` | Rendering, pointer/keyboard/slider editing, serialization, and unsaved-change guards. |
| `static/scheduling/builder.js`, `builder.css` | Staffing-day filtering, expandable anchor targets, and builder layout. |
| `static/core/site.css` | Shared site styling. |
| App `migrations/` directories | Ordered schema/data changes; some legacy table names are intentionally retained. |
| `scripts/verify_migrations.py` | Optional original-table preservation rehearsal against a separate SQLite copy. |

### Data relationships and invariants

| Model | Meaning and maintenance implications |
| --- | --- |
| Django `User` | Login credentials, active/staff/superuser flags. A new user gets an EmployeeProfile through `post_save`. |
| `EmployeeProfile` | Unique employee ID, role, contact/hour preferences, hashed clock PIN, and optional linked User. Deleted users leave archived profiles. |
| `Availability` | One recurring record per employee/weekday; unavailable days have cleared times. |
| `TimeOffRequest` | Full/partial-day inclusive ranges, status, reasons, review time and optional reviewer. Active overlaps are rejected. |
| `WeeklySchedule` | Unique Monday week start, revision, publication revision/time. Coordinates draft writes and publication. |
| `ScheduledShift` | Mutable saved draft, position/manager flag, source, and manual override reason. |
| `PublishedShift` | Separate published snapshot; draft changes do not update it. Employee deletion is protected at the profile level. |
| `CoverageSlot` | Staffing requirements for a particular week. |
| `StaffingTemplateBlock` | Reusable weekday requirements; applied explicitly to a selected week. |

Some models still use `accounts_*` table names after the app split. Query through Django models; do not infer ownership or migrations from a table-name prefix.

Schedule mutations require General Manager permission and a matching rendered revision. Builder actions lock the schedule in a transaction. `_save_shifts` deletes/replaces draft rows inside its caller's atomic transaction; calling it without that transaction can lose the prior draft on a validation failure. Publication validates saved shifts and replaces snapshots atomically.

Time intervals use local wall-clock hours. Stored end `00:00` means day-end midnight (86400 seconds/1440 minutes); start midnight is not a valid shift start. Model-level shifts/requirements may start at 12:01 AM; new/adjusted editor shifts snap to 15-minute increments, so the earliest editor start is 12:15 AM. Cross-date overnight shifts are unsupported. Keep Python and JavaScript behavior aligned when changing time rules.

## Local installation

Run commands from the repository root containing `manage.py`. Obtain the project through the owner's approved repository/access process; no repository URL is assumed here. A fresh code checkout does not contain an employee database or credentials.

### Windows PowerShell

Verify that `python --version` identifies a supported Python installation. For a new environment:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py createsuperuser
.\.venv\Scripts\python.exe manage.py check
.\.venv\Scripts\python.exe manage.py runserver 127.0.0.1:8000
```

### macOS or Linux shell

Verify that `python3 --version` is supported. For a new environment:

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-dev.txt
.venv/bin/python manage.py migrate
.venv/bin/python manage.py createsuperuser
.venv/bin/python manage.py check
.venv/bin/python manage.py runserver 127.0.0.1:8000
```

`requirements-dev.txt` includes runtime requirements plus PDF test packages. A runtime-only installation can use `requirements.txt`. Reuse an existing compatible virtual environment instead of recreating it. For an existing database, follow the backup/migration procedure before applying migrations.

Open `http://127.0.0.1:8000/` locally. The default database is root `db.sqlite3`. Use Ctrl+C to stop the development server. `runserver` is a development tool; it is not the production hosting service.

### Bootstrap application management access

1. Create the initial superuser using the command above. It prompts for credentials; do not place passwords in shell commands.
2. Sign in at `/admin/`. The new user's EmployeeProfile is normally created automatically with the Insider role.
3. Open the employee profile and set its application role to **General Manager**. Save it.
4. Open `/dashboard/` and verify Manager Tools and Schedule Builder access.
5. Use the application Employee Management workflow to create ordinary staff. Grant Django staff/superuser permissions only to designated technical administrators.

No default username/password or seed staff set is shipped. The profile-completion indicator records a profile save; it is not a forced first-login password-reset mechanism.

### Local environment selection

Settings read process environment variables directly; there is no `.env` loader configured. Export variables in the shell or configure them in the process manager before starting Django. For example, to change only the PDF heading:

```powershell
$env:STORE_NAME = "Example Store"
```

```sh
export STORE_NAME='Example Store'
```

If a shell was previously configured for production, select `DJANGO_SETTINGS_MODULE=configFiles.settings` before local commands and review inherited database settings. Always confirm which database a command will affect.

## Configuration reference

| Variable | Local behavior / production purpose |
| --- | --- |
| `DJANGO_SETTINGS_MODULE` | `manage.py`, WSGI, and ASGI default to `configFiles.settings` if unset. Use `configFiles.production` explicitly for the guarded production configuration. |
| `DJANGO_DB_PATH` | SQLite file path; defaults to repository-root `db.sqlite3`. Use an absolute persistent path for hosting and recovery work. |
| `DJANGO_SECRET_KEY` | Local settings have a development fallback. Production requires a random value at least 50 characters long, at least five distinct characters, and no `django-insecure-` prefix. |
| `DJANGO_DEBUG` | Local default is `True`; case-insensitive text `true` enables it. Production forces `DEBUG=False`. |
| `DJANGO_ALLOWED_HOSTS` | Comma-separated names; local defaults are `localhost,127.0.0.1,testserver`. Production requires explicit hosts and rejects `*`. Omit schemes/ports. |
| `STORE_NAME` | PDF heading; defaults to `Domino's`. |
| `DJANGO_CSRF_TRUSTED_ORIGINS` | Production only: comma-separated exact origins including `https://` when required by the hosting arrangement. |
| `DJANGO_TRUST_PROXY_HTTPS` | Production only: `true` trusts `X-Forwarded-Proto`. Enable only behind a trusted proxy that removes spoofed client headers. |
| `DJANGO_SECURE_HSTS_SECONDS` | Production HSTS duration; defaults to 3600 seconds. |
| `DJANGO_HSTS_INCLUDE_SUBDOMAINS` | Production boolean; defaults to `false`; enable only after confirming HTTPS for all affected subdomains. |
| `DJANGO_HSTS_PRELOAD` | Production boolean; defaults to `false`; requires a deliberate domain-owner decision. |

Production enables HTTPS redirects and secure session/CSRF cookies and collects static files to `staticfiles/`. The configured time zone is currently a code setting, `America/New_York`, with time-zone support enabled; there is no time-zone environment variable defined.

## Account administration and recovery

Website passwords require 15–64 Unicode characters without composition rules. App/admin authentication shares database-backed five-attempt, 15-minute account lockouts; successful sign-in resets account failures. Verified password replacement clears the account lockout after commit. Additional source throttling allows 30 failures per 15-minute window; only server-provided `REMOTE_ADDR` is trusted. The owner-supplied list at `accounts/data/100k-most-used-passwords-NCSC.txt` is enabled by default. See [PASSWORD_POLICY.md](PASSWORD_POLICY.md) for proxy handling, storage, recovery, and optional `DJANGO_PASSWORD_BLOCKLIST_PATH` replacement-file configuration.

Migration `accounts.0013_loginthrottle` adds shared counters. The project `createsuperuser` command rejects validation bypasses and validates noninteractive passwords too. On October 25 the owner explicitly requested clearing the local test database; create a new superuser and assign its profile the General Manager role to restart. This reset was a one-time development action, not a deployment procedure.

### Current routes and controls

| Route | Behavior and access |
| --- | --- |
| `/accounts/password/forgot/` | Public GET/HEAD; renders `registration/forgot_password.html` with General Manager contact instructions. |
| `/accounts/password/change/` | Signed-in user's existing current-password change form. |
| `/accounts/employees/<user_id>/reset-password/` | General Manager GET/POST; displays and processes `SetPasswordForm` for an eligible other account. |
| `/accounts/employees/<user_id>/delete/` | General Manager GET/POST; `delete_employee_view` displays confirmation and deletes only after exact-username confirmation. |

The staff table uses **Edit · Reset Password · Delete**, with matching plain-link styles. The actor's own row uses **Change Password** instead of a reset link. Deactivation/reactivation controls have been removed, and the old generic `account_action` route/view has been replaced by the explicit deletion route. Requests to `/accounts/employees/<user_id>/deactivate/` return 404 and do not alter the user.

### Permission layers

Application roles are `insider`, `driver`, `shift_lead`, `assistant_man`, and `gen_man`. Only the last two have manager views, and only `gen_man` may mutate schedules, decide requests, or perform privileged account changes. Shift Lead is an ordinary employee permission role with additional shift qualifications.

Django `is_staff` controls admin-site admission; `is_superuser` controls broad administrative permissions; `is_active` controls login eligibility. Those flags do not replace the application role checks. A Django superuser with an Insider profile still lacks General Manager application tools.

Assistant Managers can edit only permitted ordinary employee details, inspect drafts, and see processed staff requests without reasons. Their own pending requests/explanations remain visible personally. Preserve these boundaries in views, querysets, templates, and forged-POST tests; hiding a control is not authorization.

### Forgotten website passwords

The login page's **Forgot password?** button opens `/accounts/password/forgot/`, a standalone public HTML page directing users to contact their General Manager. It collects no account details and does not send reset emails. Changing a known password remains available at `/accounts/password/change/`.

After verifying the requester through the store process, a General Manager opens **Employee Management**, selects **Reset Password** beside the target account, enters/confirms a replacement password, and submits. The reset route is `/accounts/employees/<user_id>/reset-password/`. A successful POST redirects to Employee Management with a message; a GET only displays the form. The GM supplies the replacement through the approved channel and asks the employee to choose their own password afterward. No forced first-login change is implemented.

`reset_employee_password_view` requires login and General Manager role, accepts GET/POST only, masks both posted password fields in Django exception reports, disables response caching, locks the target User within an atomic transaction, and uses Django `SetPasswordForm` for matching, configured user-aware validators, and hashing. Ordinary employees/Assistant Managers cannot call it directly. A non-superuser cannot reset a superuser; an actor's own target redirects to the existing Change Password page. CSRF middleware protects the write. Resetting leaves active status, roles, profile data, and clock credentials unchanged. The target's previous authenticated sessions fail their password-hash check on subsequent requests; the acting GM remains signed in.

If the required manager/administrator cannot sign in or a protected account needs recovery, an authorized maintainer can use the command-line fallback:

```powershell
.\.venv\Scripts\python.exe manage.py changepassword employee_username
```

```sh
.venv/bin/python manage.py changepassword employee_username
```

Replace `employee_username` with the verified account username and allow the interactive prompts to collect the new password. Ensure the command uses the intended environment/database. Alternatively, an authorized Django User administrator can use the admin password-change form. Communicate recovery through the approved channel, then have the employee choose their own password. Do not request or attempt to retrieve the existing password/hash.

### Disabled, protected, missing, or deleted accounts

- Existing inactive accounts require review by the designated administrator. Employee Management has no account-status toggle, and submitted `is_active` values are ignored by the account-edit form. The built-in Django status flag remains available for authentication and legacy records; this change does not alter existing account statuses.
- Role and minimum/target/maximum corrections belong in the General Manager form. It enforces `minimum <= target <= maximum` and protects self/last-administrator access.
- Clock IDs/PINs are separate from website credentials. IDs are four digits; PINs are hashed and not retrievable. A new PIN replaces the old hash. Clock credentials are excluded from profile admin.
- A General Manager without superuser status cannot edit a superuser account. Refer those cases to the designated administrator.
- If the final administrator is inaccessible, an authorized operator with host/database access can create a new superuser and assign its profile the General Manager role through the bootstrap process. Review temporary access afterward; do not bypass guards with ad hoc SQL.
- A `User` deleted through the application cannot be restored through the website. Its profile/name/history remain, the user link is null, clock credentials are cleared, and review attribution to the deleted User is cleared. Reusing the username creates a new profile, not a reconnection to history. Restoring an identity requires a deliberate data-recovery plan, not a routine new account.
- A missing EmployeeProfile on an existing User can cause an attribute error in application views. The `post_save` receiver creates profiles only for newly created users. Check for an orphaned/archived profile before repair; have an authorized maintainer reconcile the relationship and unique employee ID on a backup-tested change.

Use the employee forms for normal staff changes and the **Delete** link for account removal. `delete_employee_view` serves only `/accounts/employees/<user_id>/delete/`, requires General Manager access, locks the target/administrator records, and requires the exact username on a CSRF-protected POST. The former `/deactivate/` endpoint is removed and returns 404. Self-removal, final-administrator protections, and superuser restrictions remain. Deletion is permanent at the login level; deleted/inactive employees' saved draft assignments need review before publication.

These account-workflow changes require no schema migration and do not modify existing account statuses. The built-in Django `User.is_active` field must remain available to authentication and existing active-staff filters. Removing application status controls is not a reason to remove that field, enable inactive users automatically, or rewrite employee history.

## Database operations and recovery

### Confirm the target before maintenance

From the active environment, inspect the resolved database path without printing secrets:

```sh
.venv/bin/python manage.py shell -c 'from django.conf import settings; print(settings.DATABASES["default"]["NAME"])'
```

On Windows, open the interactive Django shell to avoid command-line quoting differences:

```powershell
.\.venv\Scripts\python.exe manage.py shell
```

Then enter:

```python
from django.conf import settings
print(settings.DATABASES["default"]["NAME"])
```

### Backup

Back up before schema changes, account/data repairs, releases, and restoration attempts. Select a unique, approved backup destination with restricted access. This example uses SQLite's backup API and the configured Django connection; it refuses to overwrite an existing destination:

```python
# Run inside manage.py shell; replace the example with an absolute, approved path.
from pathlib import Path
import sqlite3
from django.db import connection

backup_path = Path("/absolute/approved/backup/location/scheduler-before-change.sqlite3")
if backup_path.exists():
    raise FileExistsError("Choose a new backup filename")
if not backup_path.parent.is_dir():
    raise FileNotFoundError("Create and secure the approved backup directory first")
connection.ensure_connection()
with sqlite3.connect(str(backup_path)) as destination:
    connection.connection.backup(destination)
with sqlite3.connect(str(backup_path)) as destination:
    print(destination.execute("PRAGMA integrity_check").fetchall())
```

Windows maintainers should supply their own absolute path, such as a `Path` built from a raw Windows string. Successful integrity output is `[('ok',)]`. Record the backup time, database path, application release, and migration state. Keep backups outside version control and disposable release folders. Assign retention, encryption/access controls, off-machine storage, and a tested recovery schedule to an owner.

Do not rely on a casual file copy of a live SQLite database: journal/WAL state may be relevant. Use the backup API or stop all writers and follow the database's complete offline-copy procedure.

### Migrations

For an existing installation, review new migrations and create a verified backup first. Using the macOS/Linux interpreter path below, or its PowerShell equivalent:

```sh
.venv/bin/python manage.py showmigrations --plan
.venv/bin/python manage.py makemigrations --check --dry-run
.venv/bin/python manage.py migrate --plan
```

Rehearse against a separate copy before applying to a working installation. Point `DJANGO_DB_PATH` at that copy, verify the resolved path, run `migrate`, and exercise the affected workflows. Restore the intended environment afterward.

The optional `scripts/verify_migrations.py` specifically reads root `db.sqlite3`, creates `.artifacts/migration-check.sqlite3`, applies migrations to that copy, and compares pre-existing `accounts_*` and `auth_user` column values by row count/digest. Run it only when that root source is the intended database:

```sh
.venv/bin/python scripts/verify_migrations.py
```

On Windows use `.\.venv\Scripts\python.exe scripts/verify_migrations.py`. It refuses to overwrite a prior verification copy. Preserve/rename an old verification artifact deliberately before another run; do not treat it as the routine backup system. It does not verify every newer app table or every business invariant and ignores an alternate configured source database path.

After a successful rehearsal, apply approved migrations to the intended installation and verify:

```sh
.venv/bin/python manage.py migrate
.venv/bin/python manage.py migrate --check
.venv/bin/python manage.py check
```

Do not delete migration files or use `--fake` merely to suppress an error. Check deployed code, migration history, database target, and schema together.

### Restore and validate

1. Identify the recovery point and obtain the operational owner's authorization for replacing current data. Record which later changes would be lost.
2. Stop all application processes and other database writers. Preserve the current database and any relevant journal/WAL files for investigation before replacement.
3. Check the selected backup's integrity, timestamp, and migration compatibility in an isolated recovery location. Use a compatible code/dependency release and rehearse startup/workflows there.
4. Restore using a controlled offline procedure to the configured persistent path. Ensure ownership/write permissions and SQLite sidecar handling are correct; do not copy old sidecars over a restored database.
5. Reconfirm `DJANGO_DB_PATH`, migration status, login/roles, availability, request history, draft revisions, published snapshots, and PDF access before reopening service.
6. Coordinate missing transactions and schedule republication with the General Manager. Record the recovery result and communicate the restored data cutoff.

A database restore affects the whole installation. A cleared draft is not automatically recoverable from its published snapshot through a website undo control. Do not replace a whole working database just to recover one shift without reviewing the wider data loss.

## Troubleshooting

### Collect evidence first

For local failures, read the terminal running `runserver`; exceptions normally appear there. For hosting, inspect the configured WSGI/ASGI service and reverse-proxy logs. This repository does not configure a dedicated log file, monitoring service, error-reporting service, or automatic alerting, so record the actual log destination in the deployment runbook. Do not enable public DEBUG pages to collect a traceback.

Match the report to the actual account role, selected week, publication state, database path, and recent release. Reproduce on fictional data or a restricted copy rather than changing employee records to experiment. Useful read-only checks are `manage.py check`, `showmigrations --plan`, `migrate --check`, and `makemigrations --check --dry-run`.

| Symptom | Investigation and corrective direction |
| --- | --- |
| Python/Django import error | Check the interpreter/virtual environment, supported Python version, and installed pinned requirements. Run from the directory containing `manage.py`. |
| `no such table` or missing-column error | Confirm database path and code version, inspect migrations, back up, then apply the intended migration chain. An incorrect path can point at a new empty database. |
| `unable to open database file` or read-only database | Check the resolved path, parent directory existence, filesystem permissions, service user, and free space. SQLite needs suitable directory access for sidecar files. |
| `database is locked` | Identify competing processes, long transactions, and stuck maintenance jobs. Close unintended writers; diagnose representative load before changing locking/timeouts or database architecture. |
| Login rejected | Check username, `is_active`, password recovery, and correct database. Clock credentials do not authenticate website logins. |
| Profile attribute error after login | Check User/EmployeeProfile linkage and signal loading; existing-user saves do not automatically repair a missing profile. Follow the controlled repair guidance above. |
| Missing manager tools / permission redirect or 403 | Check application role and server decorators. Inspect `is_staff`/`is_superuser` separately for admin access and protected accounts. |
| CSRF failure | Reload the form after login/session changes; inspect CSRF middleware/token/cookies, HTTPS scheme, host/origin, and trusted proxy configuration. Do not disable CSRF protection. |
| Disallowed host | Compare the request hostname to `DJANGO_ALLOWED_HOSTS`. Use explicit intended hosts; check proxy forwarding. |
| Redirect loop or secure-cookie login failure | Verify HTTPS termination, secure redirects/cookies, and whether trusted `X-Forwarded-Proto` accurately reflects HTTPS. Keep production settings off plain local HTTP. |
| Styles/scripts missing | Check static paths and browser network errors. In hosting, check `collectstatic`, `STATIC_ROOT`, static serving, deployed assets, and caching. |
| General Manager Save Draft remains disabled | Inspect JavaScript loading and console errors, `ScheduleEditorModel`, JSON script data, and expected DOM IDs. Compare `builder.html` and editor scripts together. |
| Drag/slider/live totals differ from saved results | Reproduce with editor-model functions and Python time helpers; check 15-minute snapping, midnight end semantics, and preview versus saved data. |
| Stale revision message | Another schedule write advanced the week. Reload and reconcile changes; retain revision checks rather than bypassing them. |
| Save validation fails but attempted shifts remain visible | The stored transaction rolled back; valid input was retained as a browser preview. Check both preview and saved list and the server ValidationError. |
| Generate Draft leaves gaps | Check whole-block coverage, eligible positions, active status, availability, approved requests, maximum hours, and existing employee/day assignments. No second generated shift is added for an already assigned day. |
| Coverage count seems wrong | Inspect segment boundaries, additive overlapping blocks, hard conflicts/manual reasons, assigned position, manager flag, and distinct employee counting. A Manager-category shift does not also fill Insider/Shift Lead demand. |
| Posted schedule ignores edits | Confirm Save Draft, publication/republication, correct week, and the separate PublishedShift snapshot. Approval of time off does not rewrite it. |
| Publication fails after account changes | Check inactive/deleted staff, qualifications, times, and blocking conflicts on all saved shifts. Reassign or correct the draft before publishing. |
| Time-off overlap error seems unexpected | Check inclusive dates, repeated partial-day times, existing pending/approved requests, and day-end midnight. Denied requests do not block new active requests. |
| PDF gives 404 or contains unexpected rows | Check a published week, manager versus employee access scope in `published_schedule_pdf`, and passed snapshot rows. The PDF builder itself does not enforce access. |
| PDF import/render/test error | Check ReportLab/runtime dependencies, development extraction packages when testing, supplied row fields, and text/layout with a rendered PDF. |

For excessive queries or slow generation, reproduce with representative fictional staff/requirements, measure the failing request, and inspect related-object loading and repeated validation queries in the relevant report/service. Preserve permission checks, override rules, and saved work while improving performance.

## Fixing bugs and verifying changes

1. Capture a reproducible report and inspect the current working tree. Preserve unrelated in-progress changes.
2. Trace the route through its view, form, model/service, and template/editor code using the source map. Read the function comments describing inputs, state requirements, outputs, and side effects.
3. Reproduce on isolated fictional data. For a permission defect, check both visible content and direct unauthorized requests. For a write defect, inspect rollback and existing records as well as the response.
4. Make the smallest complete fix. Add a meaningful regression test for behavior defects. Keep Python and JavaScript validation consistent, and add a migration only when schema/data changes require it.
5. Run the appropriate checks below, then the relevant browser workflow. Document the result, remaining limits, and whether a schema change or deployment action is needed.
6. Have the change reviewed, prepare a backup/release/rollback plan when applicable, and release through the approved process.

### Automated checks

Use the active development environment. PowerShell equivalents replace `.venv/bin/python` with `.\.venv\Scripts\python.exe`:

```sh
.venv/bin/python manage.py check
.venv/bin/python manage.py makemigrations --check --dry-run
.venv/bin/python manage.py test --noinput
.venv/bin/python -m pip check
```

Target a relevant app during diagnosis, for example `manage.py test scheduling --noinput`, then run the available full suite for the final behavioral change. Django tests use a separate test database; do not repoint test settings at a working employee database.

For browser-script edits, Node can syntax-check files without installing frontend dependencies:

```sh
node --check static/scheduling/editor-model.js
node --check static/scheduling/editor.js
node --check static/scheduling/builder.js
```

The local checkout also contains a dependency-free Node regression file that can be run when present:

```sh
node --test scripts/tests/editor-snapping.test.js
```

The existing `.gitignore` excludes `tests.py`, `test_*.py`, `scripts/tests/`, and Node package manifests. Some tests remain locally or are already tracked; a fresh clone can discover fewer tests. Record the actual tests discovered and run. Do not claim the historical 105 Django/13 editor tests were reproduced, or prescribe `npm test` without the required manifests/suite. Reproducible CI requires an explicit project decision about publishing the excluded tests.

The latest October 25 run passed **69 Django tests**, including **23 account tests**. Account regressions cover the standalone help page, reset permissions/validation/login sessions, protected administrator targets, exact-username deletion, retained business history, CSRF, rejection of the removed endpoint, and ignored forged `is_active` form values. Django system checks, model/migration consistency, and whitespace checks also passed. This is the recorded implementation result, not a promise that every clone contains the same locally retained tests.

### Manual acceptance

Follow [BROWSER_ACCEPTANCE.md](BROWSER_ACCEPTANCE.md) with fictional accounts covering all five roles. Verify login/password/logout, the separate forgotten-password help page, GM reset/validation/superuser restrictions, profile/availability, partial/full-day requests, assistant privacy, account guards, draft save/rollback/stale revisions, overrides, generation preserving work, both clear actions, publication privacy, and employee/team PDF scope.

Check desktop, tablet, and phone sizes; pointer/touch, keyboard focus, sliders, labels, errors, internal scrolling, and actual PDF print layout. Record real screenshots/results and distinguish emulated from physical-device testing. Syntax and automated response tests do not establish visual acceptance.

## Production preparation and release

No hosting provider, production server package, domain, TLS certificate, process manager, monitoring service, or backup automation is selected/configured by this repository. Complete those operational choices before treating the site as deployed. WSGI and ASGI entry points are `configFiles.wsgi:application` and `configFiles.asgi:application`; install and configure the chosen production server explicitly rather than assuming it is in requirements.

### Release procedure

1. Record the approved code revision, dependency versions, schema changes, and rollback compatibility. Preserve a tested prior release and verified database backup.
2. Prepare persistent SQLite storage, service permissions, secrets, explicit hostnames, HTTPS termination, static serving, and any trusted proxy/origin configuration. Keep storage outside disposable releases.
3. Set `DJANGO_SETTINGS_MODULE=configFiles.production` and all required environment values. Production settings force DEBUG off and reject a weak/missing secret or missing/wildcard hosts.
4. In the release environment, install the pinned runtime dependencies and chosen server. Verify dependencies and run deployment checks.
5. Rehearse migrations and workflows against a protected database copy. Schedule a maintenance period if needed, then apply approved migrations to the intended persistent database.
6. Collect/serve static assets, start/restart the configured service, and verify the actual URL through the HTTPS proxy.
7. Complete role-based smoke tests, inspect errors, confirm persistence after a service restart, and record acceptance. Tell the General Manager when the release is available.

Representative commands, with the intended production environment already set, are:

```sh
.venv/bin/python -m pip check
.venv/bin/python manage.py check --deploy --settings=configFiles.production
.venv/bin/python manage.py migrate --plan --settings=configFiles.production
.venv/bin/python manage.py migrate --settings=configFiles.production
.venv/bin/python manage.py collectstatic --noinput --settings=configFiles.production
.venv/bin/python manage.py migrate --check --settings=configFiles.production
```

Use the PowerShell interpreter path on Windows. These commands are release instructions, not evidence that deployment has occurred. `collectstatic` gathers files; the host must still serve them. Review deployment warnings deliberately: one-hour HSTS, disabled subdomain coverage, and disabled preload are current choices, not reasons to enable domain-wide policy without approval.

After deployment, test HTTPS/host handling, authentication/logout, CSRF forms, employee/assistant restrictions, draft generation/save, explicit publication, midnight closing, scoped PDFs, static assets, and database persistence. Run a backup/restore rehearsal and repeat device acceptance at the deployed address.

### Rollback

If a release fails, coordinate with the operational owner, preserve failure evidence, and stop affected writes. A code-only rollback is appropriate only when the earlier code/dependencies remain compatible with the current schema and data. Restore the prior release/assets/configuration together and recheck key workflows.

For schema/data changes, use a rehearsed reverse migration only if it is actually reversible and preserves required data; otherwise use the approved database-recovery plan. A backup restore loses later transactions, so agree on the recovery point and reconciliation before replacement. Verify publication and account permissions after rollback and record the outcome.

## Routine maintenance and known limits

| Activity | Owner and expected evidence |
| --- | --- |
| Account/role and recovery-contact review | General Manager with administrator; current authorized staff and escalation details. |
| Backup monitoring and restore drills | IT/hosting owner; successful backup records, retention checks, and demonstrated recovery. |
| Dependency updates | IT maintainer; reviewed package changes, updated pins, passing relevant checks/tests and acceptance before release. |
| Error, storage, and performance review | IT/hosting owner; actionable service errors, free-space checks, and representative workload evidence. |
| Release and configuration records | IT maintainer; deployed revision, migration state, environment ownership, and rollback compatibility without secret values. |
| Documentation review | Project owner/maintainer after workflow changes; guides match UI labels, permissions, commands, and known limits. |

The repository does not implement employee self-registration, forgotten-password emails, employee request editing/cancellation, automatic notifications, automatic backups, draft undo/history, cross-date overnight shifts, payroll elapsed-hour calculations, or an optimal scheduling solver. Stored clock credentials do not establish an integration with an external time-clock service.

Generation intentionally preserves all saved shifts, fills whole requirements, and adds at most one new shift per employee/day. Minimum/target/requested hours are goals. Manual reasons may permit availability, approved-time-off, overlap, and maximum-hour exceptions, but do not waive active status, qualifications, or valid times. Coverage gaps do not independently block publication, so managerial review remains necessary.

Visual/device acceptance, representative store-load evaluation, and actual hosted-environment verification remain separate work. Record completed checks and unresolved limitations explicitly rather than carrying forward historical results as current evidence.
