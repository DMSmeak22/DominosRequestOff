# Domino's Employee Availability and Schedule Builder

Django capstone application for employee availability, time-off review, reusable staffing templates, and weekly schedule publication. Features include Shift Leads, read-only Assistant Manager drafts, full-day sliders, hashed clock PINs, retained account history, and published schedule PDFs. Final documentation updated October 26, 2026. The [capstone completion record](docs/capstone/RUBRIC_TRACKER.md) records all 14 requirements as complete, with 30/30 self-assessed points.

Use [USER_DOCUMENTATION.md](docs/USER_DOCUMENTATION.md) for website instructions and account support, and [IT_DOCUMENTATION.md](docs/IT_DOCUMENTATION.md) for setup, recovery, troubleshooting, and maintenance.

## License and permitted use

Dylan Smeak developed this application for his CMSCI 475 capstone at Mount St. Mary’s University. The University, his instructor, and his designated project client may copy, install, run, and demonstrate the project free of charge for capstone review, testing, and evaluation.

Scheduling actual employees, including a live pilot at one store, requires a separate written agreement with Dylan before use. The agreement identifies the authorized stores and specifies any fees for hosting the application. See [LICENSE.txt](LICENSE.txt) and [third-party notices](THIRD_PARTY_NOTICES.md).

## Local setup

Use Python 3.12 or newer (required by Django 6.0) and PowerShell from the repository root:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py runserver
```

Existing installations should reuse their virtual environment. Before upgrading a database, preserve a backup and test migrations on a copy. `scripts/verify_migrations.py` performs that check for the original project schema without modifying the working database. It deliberately refuses to overwrite its previous verification copy.

For a fresh database, create a Django superuser with `manage.py createsuperuser`. Its employee profile is created automatically; use Django admin to set that profile's role to General Manager, then use the application's manager pages for scheduling and account workflows. Application roles and Django staff/superuser flags are separate.

Website passwords require **15–64 characters** with no character-composition rules. Five incorrect attempts lock the account for 15 minutes; a successful sign-in resets its failure count. App/admin sign-in share persistent protection, with additional source throttling. The supplied `100k-most-used-passwords-NCSC.txt` is bundled and enabled as the default password blocklist. See [PASSWORD_POLICY.md](docs/PASSWORD_POLICY.md) for recovery, configuration, and the requested fresh test-database setup.

## Verification

Final verification on October 26, 2026 passed **115 Django tests**, **six editor regression checks**, Django system checks, and model/migration consistency checks. Coverage includes employee cover positions, shift coverage counting, password policy, the supplied blocklist, and login protection. Install `requirements-dev.txt` to run the PDF assertions. Django tests run against a separate in-memory database. System and migration checks are available in every clone.

```powershell
.\.venv\Scripts\python.exe manage.py test
.\.venv\Scripts\python.exe manage.py check
.\.venv\Scripts\python.exe manage.py makemigrations --check --dry-run
```

`accounts/tests.py` covers password help/reset permissions, password validation and sessions, confirmed deletion/history, and removal of account-status controls. `scheduling/tests.py` covers generation, coverage qualifications, manager overrides, draft actions, publication and PDF privacy. `timeoff/tests.py` checks assistant staff-request restrictions, personal request access and review permissions. `core/tests.py` covers dashboard query limits, personal shifts, publication updates and role-specific pending counts.

The local editor regression suite runs with `node --test scripts/tests/editor-snapping.test.js`; no Node build step is needed to run the app. The existing Git exclusions keep some tests and Node manifests local, so a fresh clone may contain fewer tests. See [BROWSER_ACCEPTANCE.md](docs/BROWSER_ACCEPTANCE.md) for verification evidence and the reusable walkthrough, and [DELIVERY.md](docs/DELIVERY.md) for optional deployment settings.

## Permissions

The login page's **Forgot password?** button opens a separate help page directing employees to their General Manager. General Managers use **Edit · Reset Password · Delete** in Employee Management; Reset Password and Delete are matching text links. Their own row uses **Change Password**. Account deactivation/reactivation controls are removed. Deletion still requires exact-username confirmation, retains archived business history, and enforces administrator protections.

| Action | Employee | Assistant manager | General manager |
| --- | --- | --- | --- |
| Update own contact information, requested hours, availability | Yes | Yes | Yes |
| Submit and view own time-off requests | Yes | Yes | Yes |
| View own published schedule | Yes | Yes | Yes |
| View all published staff schedules | No | Yes | Yes |
| View active-staff availability overview | No | Yes | Yes |
| Edit ordinary employee contact/details | No | Yes | Yes |
| Create/delete accounts, reset employee passwords, clock credentials, roles/hour limits | No | No | Yes |
| View unpublished schedules and weekly hours | No | Yes | Yes |
| Edit manager accounts | No | No | Yes |
| View approved/denied staff request names, dates and partial-day times | Own only | Yes | Yes |
| View pending staff requests or their aggregate count | No | No | Yes |
| View other employees' submitted/denial reasons or approve/deny | No | No | Yes |
| Edit drafts, manage coverage, generate, publish | No | No | Yes |

## Scheduling workflow

Dashboards show upcoming personal shifts and a current-week publication link. The full weekly calendar and shift list are on the Schedule page. The manager dashboard does not prepare an unused four-week schedule overview.

1. Employees enter availability and requested weekly hours; the general manager sets minimum, target, and maximum hours.
2. General manager opens Schedule Builder and selects a week.
3. Use day tabs and draggable shift bars. Dragging, side-panel sliders, and keyboard adjustments snap times to clock-aligned 15-minute increments. Keyboard arrows move a bar; Shift adjusts the end and Alt the start. Ctrl no longer enables one-minute adjustments. New/adjusted editor shifts last at least 15 minutes and start no earlier than 12:15 AM. Existing saved times remain unchanged until you adjust that shift. Add/remove individual shifts, select each shift's position, then Save Draft. The weekly text editor has been removed.
4. The name and side panel show **daily** hours, with saved versus live preview labels. Weekly totals remain at the bottom. General Managers retain the final scheduling decision: a recorded reason permits manual exceptions to availability, approved time off, overlaps, or maximum weekly hours. Reasons remain saved on draft shifts for review. Saved exceptions count toward staffing coverage and can be published; each availability/time-off exception needs a reason on that shift. An override that creates an overlap or exceeds the weekly maximum also covers the affected previously saved shifts. Qualifications, active status, and valid times remain required. Automatic generation never applies overrides. Coverage checks reflect saved work; a failed save preserves the previous draft and keeps the attempted edits as an unsaved preview.
   The builder groups Save Draft, Generate Draft, and Clear Chosen Day above the editor. Coverage gaps open near the top. Weekly Requirements, Reusable Staffing Template, and Weekly Hours are expandable sections with summaries; staffing sections show one weekday at a time, and add/edit forms expand when needed. Publish remains a separate final action. Assistant Managers can inspect weekly requirements and hours without editing controls.
5. Configure reusable Monday-Sunday staffing blocks, then explicitly apply them to the selected week. Applying replaces only that week's requirements, never shifts. Date-specific exceptions are still available. Overlapping blocks add their staffing needs.
6. Generate Draft provides a starting point for manager review, filling whole staffing blocks while preserving every saved manual and generated shift. An employee with any saved or newly generated shift on a day cannot receive another generated shift that day. Each saved employee/day can satisfy only one whole staffing requirement. Partially covered blocks are not split into new shifts; review reported unfilled blocks and hour totals, then make manual corrections or record justified overrides. These limits are intentional; a weighted optimizer is not part of the current scope. Edited generated shifts become manual assignments. Generation never publishes. Clear Schedule removes the selected week's entire saved draft and discards its unsaved previews, retaining staffing requirements, published shifts, and all other weeks. To rebuild a day, select its day tab and use Clear Chosen Day, which removes only that day's saved draft shifts and retains staffing requirements and published shifts. Clear Chosen Day also removes that day's preview shifts while retaining unsaved edits on other days; save those remaining edits separately.
7. Publish Saved Draft validates assignments and atomically replaces the published snapshot. Draft edits remain private until republished. Managers can download the published team PDF; other employees can export only their own shifts.

Every schedule write checks the rendered revision and General Manager permission on the server. Assistant Managers see only read-only draft tables and summaries. Unsaved edits guard other forms and navigation. Live checks are previews; server validation remains authoritative.

Coverage is evaluated per time segment with additive demand, including overlapping blocks and split shifts. Reports and generation use the employee's primary-role qualifications plus the General Manager's **Able to cover** selections (Driver, Insider, Shift Lead) on Create/Edit Employee. Existing role qualifications are always retained. Any employee qualified for a position can fill it when assigned that position for the shift; a Shift Lead assigned as Driver counts toward Driver demand only. Manager coverage requires an Assistant or General Manager and is an explicit shift flag; selecting Driver clears that flag. One employee is counted once within each coverage period/category. Cover positions do not change account roles or permissions.

## Clock inputs and full-day scheduling

Availability uses 15-minute AM/PM dropdowns, retaining any saved off-increment value as an additional valid option. Unavailable days clear their times. Other time forms retain explicit AM/PM labels.

Shifts and staffing requirements can start at **12:01 AM** and end through **12:00 AM (midnight ending that day)**. A midnight end is stored as `00:00` and calculated as minute 1440. Zero-duration, reversed intervals and midnight starts are rejected for shifts. The existing app had no cross-date overnight shifts; that restriction remains. Split post-midnight work into its own dated day. Availability retains its existing whole-day `12:00 AM-12:00 AM` behavior.

A `9:30 AM-12:00 AM` shift is 14.5 local clock hours. Sunday closing stays in Sunday's week. These are wall-clock hours, matching existing behavior; daylight-saving elapsed-hour payroll calculations are outside this scheduler.

New migrations backfill existing shift positions from account roles, and published positions from each published role snapshot. Stored times and existing publications are preserved.

## Time off

Requests support inclusive date ranges and full or partial days. Partial-day times repeat on every included date. Adjacent nonoverlapping partial-day requests are allowed; overlapping active requests are rejected. Acknowledgment is required. Approved requests conflicting with existing draft or published shifts appear in the general manager's correction list. Correct the draft and republish; approval does not silently rewrite a published schedule.

Assistant Managers see only approved/denied staff requests, including names, dates and partial-day times. Staff pending requests, the pending staff count, submitted reasons and denial explanations are hidden. Their own requests remain available through My Requests and the personal dashboard, including pending statuses and denial explanations. General Managers retain full request visibility and decision controls.

## Environment and delivery boundaries

The application uses `America/New_York`. `STORE_NAME` (optional PDF heading), `DJANGO_DB_PATH`, `DJANGO_SECRET_KEY`, `DJANGO_DEBUG`, and `DJANGO_ALLOWED_HOSTS` can be supplied through the environment. The default debug setting and development secret are for local use only. Public deployment and host configuration have not been performed. An opt-in `configFiles.production` configuration now requires a strong secret and explicit hosts, forces DEBUG off, and enables HTTPS/secure cookies. See `docs/DELIVERY.md` before using it.

The final requirement review and Dylan's testing confirmations are recorded in the [capstone completion record](docs/capstone/RUBRIC_TRACKER.md). Earlier targeted Chrome verification confirmed the account-action layout and reset-form navigation. Detailed per-device results and screenshots are not included in this checkout. [BROWSER_ACCEPTANCE.md](docs/BROWSER_ACCEPTANCE.md) remains available for regression checks after future changes.

The project retains one database, `db.sqlite3`, for development and manual testing. The optional migration-verification script creates a separate copy when explicitly run; it is not part of manual-test startup. Do not commit databases or real employee data. Prepare the database for store use before any future hosting rollout.
