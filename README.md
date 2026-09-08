# Domino's Employee Availability and Schedule Builder

Django capstone application for employee availability, time-off review, staffing coverage, and weekly schedule publication. Implementation follows the September–November 2026 milestone plan. The September 6 follow-through adds a visual day editor, AM/PM inputs, store-hour validation, and delivery configuration. See `docs/IMPLEMENTATION_STATUS.md` for current status and `docs/BROWSER_ACCEPTANCE.md` for the remaining walkthrough.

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

## Verification

```powershell
.\.venv\Scripts\python.exe manage.py test
.\.venv\Scripts\python.exe manage.py check
.\.venv\Scripts\python.exe manage.py makemigrations --check --dry-run
```

`core/test_milestones.py` covers integrated permissions, availability, time off, publication privacy, coverage, and generation. `core/test_migrations.py` exercises the old-to-new date and publication backfills. Other app test modules retain and update the original regression coverage.

Editor development checks (Node.js 22.18 or newer):

```powershell
npm.cmd ci --ignore-scripts
npm.cmd test
```

Run the Django suite first to generate the fictional Django-rendered HTML fixture for the editor integration test. Editor tests use jsdom and do not establish visual browser/device acceptance. No Node build step is needed to run the Django app.

Current verification: **86 Django tests and 12 editor tests pass**. See `docs/IMPLEMENTATION_STATUS.md` for the seven-area audit and `docs/DELIVERY.md` for optional deployment settings and checks.

## Permissions

| Action | Employee | Assistant manager | General manager |
| --- | --- | --- | --- |
| Update own contact information, requested hours, availability | Yes | Yes | Yes |
| Submit and view own time-off requests | Yes | Yes | Yes |
| View own published schedule | Yes | Yes | Yes |
| View all published staff schedules | No | Yes | Yes |
| View active-staff availability overview | No | Yes | Yes |
| Edit ordinary employee contact/details | No | Yes | Yes |
| Create/deactivate accounts or change roles/hour limits | No | No | Yes |
| Edit manager accounts | No | No | Yes |
| View request names/dates | Own only | Yes | Yes |
| View other employees' request reasons or approve/deny | No | No | Yes |
| Edit drafts, manage coverage, generate, publish | No | No | Yes |

## Scheduling workflow

1. Employees enter availability and requested weekly hours; the general manager sets minimum, target, and maximum hours.
2. General manager opens Schedule Builder and selects a week.
3. Use the day tabs and shift bars to review each day. Drag bars to move or resize in 15-minute steps, or use keyboard arrows (Shift changes the end; Alt changes the start). The side panel accepts exact AM/PM times, shows constraints/requests and live weekly totals, and can add or clear shifts. The weekly text editor remains available, including without JavaScript; enter `9:30 AM-5:00 PM` and separate split shifts with `;`. Save Draft before another action.
4. An availability exception requires a reason. Approved time off, overlaps, and maximum hours cannot be overridden.
5. Add coverage slots with a date in the selected week, times, role, and employee count. Same-role slots cannot overlap.
6. Generate Draft rebuilds generated assignments and preserves manual assignments. Changed automatic shifts saved manually become manual assignments. Review unfilled coverage, invalid preserved assignments, and hour goals.
7. Publish Saved Draft validates assignments and replaces the published snapshot atomically. Editing drafts does not change employee-visible shifts until republishing. A published empty draft clears the visible shifts for that week.

All builder mutations require the revision rendered by the page. Unsaved visual/text edits block other form actions until saved and prompt before navigating away. Live side-panel checks are previews; server validation remains authoritative. Coverage and the bottom hours table describe the saved draft.

Generation is a deterministic heuristic, not an optimizer. It processes slots with fewer eligible employees first and prioritizes employees below minimum, target, and requested hours, followed by shift count, assigned hours, and employee ID. Minimum/target/requested hours are goals; maximum hours are hard limits. Either manager role can fill manager coverage; insiders and drivers remain separate.

## Clock inputs and store hours

Time fields use a 12-hour clock with explicit AM/PM, independent of the device's time display setting. For example, enter `9:30 AM`, `5:00 PM`, or `12:00 AM`. The builder uses `9:30 AM-5:00 PM; 9:00 PM-12:00 AM` for split shifts.

Shifts and coverage start no earlier than **9:30 AM** and end no later than **12:00 AM**, meaning midnight at the end of the selected day. `12:00 PM` is noon. An end such as `1:00 AM` is rejected; work after midnight is outside this scheduling window. These limits apply to manual assignments, generation, and publication and cannot be overridden by an availability reason.

Midnight ends are supported consistently for availability, partial-day time off, coverage, shift overlaps, and weekly hours. A `9:30 AM-12:00 AM` shift counts as 14.5 local clock hours. A Sunday closing shift belongs entirely to Sunday's week. Published views label midnight explicitly, and dashboard closing shifts remain visible until midnight. Availability and partial-day requests can describe hours outside the scheduling window; only shifts and staffing coverage enforce store hours. For availability or partial-day requests, `12:00 AM-12:00 AM` describes the whole selected day.

Existing stored times need no schema migration. Existing draft shifts outside the new store hours must be corrected before publishing. Existing publications remain visible until republished. The server retains support for earlier 24-hour submissions, while forms and saved grid values display AM/PM.

## Time off

Requests support inclusive date ranges and full or partial days. Partial-day times repeat on every included date. Adjacent nonoverlapping partial-day requests are allowed; overlapping active requests are rejected. Acknowledgment is required. Approved requests conflicting with existing draft or published shifts appear in the general manager's correction list. Correct the draft and republish; approval does not silently rewrite a published schedule.

## Environment and delivery boundaries

The application uses `America/New_York`. `DJANGO_DB_PATH`, `DJANGO_SECRET_KEY`, `DJANGO_DEBUG`, and `DJANGO_ALLOWED_HOSTS` can be supplied through the environment. The default debug setting and development secret are for local use only. Public deployment and host configuration have not been performed. An opt-in `configFiles.production` configuration now requires a strong secret and explicit hosts, forces DEBUG off, and enables HTTPS/secure cookies. See `docs/DELIVERY.md` before using it.

Browser screenshots and desktop/tablet/phone visual acceptance remain pending because the browser runtime had no connected browser. Responsive CSS and server-rendered pages have automated coverage, which is not a substitute for visual testing. Midnight handling and store-hour boundaries have automated acceptance coverage in `core/test_clock.py`. The browser walkthrough remains pending.

The project retains one database, `db.sqlite3`, for development and manual testing. On September 6, the three backup/verification/browser-test database copies under `.artifacts/` were removed at the user's request; the root database and its data were retained. Follow `docs/BROWSER_ACCEPTANCE.md` to test against that database. The optional migration-verification script creates a separate copy when explicitly run; it is not part of manual-test startup. Do not commit databases or real employee data. The user will clear test data before hosting. No Git commit, push, or deployment was performed during this implementation session.
