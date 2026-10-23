# Domino's Employee Availability and Schedule Builder

Django capstone application for employee availability, time-off review, reusable staffing templates, and weekly schedule publication. Features include Shift Leads, read-only Assistant Manager drafts, full-day sliders, hashed clock PINs, retained account history, and published schedule PDFs. See [the current implementation status and remaining plan](docs/IMPLEMENTATION_STATUS.md) for the October 23, 2026 codebase review, and [the September implementation report](docs/IMPROVEMENTS_2026-09-22.md) for historical decisions. Browser visual acceptance remains pending.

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

The complete regression suites and Node package manifests are kept locally under the repository's existing exclusion policy. The results below describe this development checkout; a fresh GitHub clone does not contain the full suites. Install `requirements-dev.txt` to run the local PDF assertions. System and migration checks are available in every clone.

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

Verification rerun October 23, 2026: **105 Django tests and 13 editor tests pass**. See `docs/IMPLEMENTATION_STATUS.md` for the current feature inventory and remaining plan, and `docs/DELIVERY.md` for optional deployment settings and checks.

## Permissions

| Action | Employee | Assistant manager | General manager |
| --- | --- | --- | --- |
| Update own contact information, requested hours, availability | Yes | Yes | Yes |
| Submit and view own time-off requests | Yes | Yes | Yes |
| View own published schedule | Yes | Yes | Yes |
| View all published staff schedules | No | Yes | Yes |
| View active-staff availability overview | No | Yes | Yes |
| Edit ordinary employee contact/details | No | Yes | Yes |
| Create/deactivate/delete accounts, clock credentials, roles/hour limits | No | No | Yes |
| View unpublished schedules and weekly hours | No | Yes | Yes |
| Edit manager accounts | No | No | Yes |
| View request names/dates | Own only | Yes | Yes |
| View other employees' request reasons or approve/deny | No | No | Yes |
| Edit drafts, manage coverage, generate, publish | No | No | Yes |

## Scheduling workflow

1. Employees enter availability and requested weekly hours; the general manager sets minimum, target, and maximum hours.
2. General manager opens Schedule Builder and selects a week.
3. Use day tabs and draggable shift bars. Drag in 15-minute steps; use the side-panel sliders for exact minutes. Keyboard arrows move a bar; Shift adjusts the end, Alt the start, and Ctrl uses one-minute steps. Add/remove individual shifts, select each shift's position, then Save Draft. The weekly text editor has been removed.
4. The name and side panel show **daily** hours, with saved versus live preview labels. Weekly totals remain at the bottom. Availability exceptions require a reason; approved time off, overlap, qualifications, and maximum hours cannot be overridden.
5. Configure reusable Monday-Sunday staffing blocks, then explicitly apply them to the selected week. Applying replaces only that week's requirements, never shifts. Date-specific exceptions are still available. Overlapping blocks add their staffing needs.
6. Generate Draft fills shortages while preserving every saved manual and generated shift. Edited generated shifts become manual assignments. Review unfilled time periods and hour totals. Generation never publishes and is a deterministic heuristic, not an optimizer.
7. Publish Saved Draft validates assignments and atomically replaces the published snapshot. Draft edits remain private until republished. Managers can download the published team PDF; other employees can export only their own shifts.

Every schedule write checks the rendered revision and General Manager permission on the server. Assistant Managers see only read-only draft tables and summaries. Unsaved edits guard other forms and navigation. Live checks are previews; server validation remains authoritative.

Coverage is evaluated per time segment with additive demand, including overlapping blocks and split shifts. Existing role-based qualifications remain: Drivers cover Driver requirements; Insiders cover Insider requirements; Assistant/General Managers cover Manager requirements. Shift Leads may cover Insider or Shift Lead requirements according to their shift position. Manager coverage is an explicit shift flag, independent of the position title; Shift Leads cannot receive it. One employee cannot cover two simultaneous categories.

## Clock inputs and full-day scheduling

Availability uses 15-minute AM/PM dropdowns, retaining any saved off-increment value as an additional valid option. Unavailable days clear their times. Other time forms retain explicit AM/PM labels.

Shifts and staffing requirements can start at **12:01 AM** and end through **12:00 AM (midnight ending that day)**. A midnight end is stored as `00:00` and calculated as minute 1440. Zero-duration, reversed intervals and midnight starts are rejected for shifts. The existing app had no cross-date overnight shifts; that restriction remains. Split post-midnight work into its own dated day. Availability retains its existing whole-day `12:00 AM-12:00 AM` behavior.

A `9:30 AM-12:00 AM` shift is 14.5 local clock hours. Sunday closing stays in Sunday's week. These are wall-clock hours, matching existing behavior; daylight-saving elapsed-hour payroll calculations are outside this scheduler.

New migrations backfill existing shift positions from account roles, and published positions from each published role snapshot. Stored times and existing publications are preserved.

## Time off

Requests support inclusive date ranges and full or partial days. Partial-day times repeat on every included date. Adjacent nonoverlapping partial-day requests are allowed; overlapping active requests are rejected. Acknowledgment is required. Approved requests conflicting with existing draft or published shifts appear in the general manager's correction list. Correct the draft and republish; approval does not silently rewrite a published schedule.

## Environment and delivery boundaries

The application uses `America/New_York`. `STORE_NAME` (optional PDF heading), `DJANGO_DB_PATH`, `DJANGO_SECRET_KEY`, `DJANGO_DEBUG`, and `DJANGO_ALLOWED_HOSTS` can be supplied through the environment. The default debug setting and development secret are for local use only. Public deployment and host configuration have not been performed. An opt-in `configFiles.production` configuration now requires a strong secret and explicit hosts, forces DEBUG off, and enables HTTPS/secure cookies. See `docs/DELIVERY.md` before using it.

Browser screenshots and desktop/tablet/phone visual acceptance remain pending because the browser runtime had no connected browser. Responsive CSS and server-rendered pages have automated coverage, which is not a substitute for visual testing. Midnight handling and full-day boundaries have automated acceptance coverage in `core/test_clock.py`. The browser walkthrough remains pending.

The project retains one database, `db.sqlite3`, for development and manual testing. On September 6, the three backup/verification/browser-test database copies under `.artifacts/` were removed at the user's request; the root database and its data were retained. Follow `docs/BROWSER_ACCEPTANCE.md` to test against that database. The optional migration-verification script creates a separate copy when explicitly run; it is not part of manual-test startup. Do not commit databases or real employee data. The user will clear test data before hosting. No Git commit, push, or deployment was performed during this implementation session.
