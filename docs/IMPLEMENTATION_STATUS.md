# Implementation status and remaining plan

Reviewed October 23, 2026 against the local codebase and changes since `7751c99` (`Add schedule builder with automatic scheduling and publication`). This is the current status document; the September 22 report records the earlier implementation session. This review prepares changes for a commit. It does not commit, push, or deploy the application.

## Project structure and completed foundation

The project is a Django 6.0.4 application using server-rendered templates, plain JavaScript, CSS, and one canonical development database, root `db.sqlite3`. There is no JavaScript build step. Python 3.12 or newer is required by the pinned Django version. The configured local timezone is America/New_York.

| Component | Implemented responsibilities |
| --- | --- |
| `accounts/` | Authentication, automatic profiles, contact/requested-hour updates, application roles, account administration, password changes, and clock credentials. |
| `availability/` | Seven-day availability, atomic form saves, and a manager overview with employee-type filters. |
| `timeoff/` | Full/partial-day date-range requests, acknowledgment, overlap validation, review decisions, reasons, and schedule-conflict reporting. |
| `scheduling/` | Weekly drafts, shift validation, staffing requirements/templates, generation, publication snapshots, calendars, and PDF export. |
| `core/` | Home/dashboard views, shared forms and clock calculations, midnight display filters, and shared navigation. |
| `templates/` and `static/` | Role-aware pages, responsive styles, shift editor, live conflict/hour previews, and keyboard/pointer controls. |
| `configFiles/` | URL routing, environment configuration, SQLite setup, and optional guarded production settings. |
| `scripts/verify_migrations.py` | Optional migration rehearsal on a separate copy; not part of ordinary manual-test startup. |

The existing history progresses from the initial employee application (April 15), automatic profiles and availability, Git exclusions, request-off entry, and the May working version to the September 8 scheduling/publication commit. The pending changes extend that foundation.

## Accounts, access, and navigation

- Django usernames identify logins; automatic profiles retain unique legacy employee identifiers, including when a deleted username is reused or a username exceeds the legacy field length.
- Profiles retain preferred name, phone, email, requested weekly hours, and completion state. General Managers control roles and minimum/target/maximum hours; minimum <= target <= maximum is validated.
- Roles are Driver, Insider, Shift Lead, Assistant Manager, and General Manager. Shift Leads have employee access. Application roles remain separate from Django staff/superuser flags.
- Assistant Managers can inspect staff availability, published schedules, unpublished drafts, coverage, and weekly hours, and edit ordinary employee contact/details. Builder POSTs are rejected before mutation. Request decisions, account creation/removal, clock credentials, roles, and hour limits remain General Manager-only.
- Self-service password changes use Django's current-password validation and retain the authenticated session.
- Optional clock IDs require exactly four ASCII digits and preserve leading zeros. Numeric PINs are masked and hashed; blank edits keep the hash. Credentials are omitted from ordinary staff lists, editor payloads, schedules, PDFs, and profile admin forms. Sensitive PIN/password POST parameters are marked for error-report filtering.
- Deactivate and Delete are separate confirmed actions requiring the exact username and a CSRF-protected POST. Self-removal, self-demotion, removal of the last required administrator, and non-superuser management of a superuser are guarded.
- Deactivation prevents login and allows later reactivation. Deletion removes the login and clock credentials while retaining an archived profile/name, availability, shifts, and requests. Review attribution becomes null. Archived/inactive draft assignments require correction before publication.
- Employee dashboards provide navigation, current-week publication status, recent request decisions, upcoming shifts, and publication updates. Manager dashboards provide tools and a website guide. Visible copy focuses on using the application.
- Visible logout forms use CSRF-protected POSTs and return to `/accounts/login/`.

## Availability and time off

- Employees save all seven days atomically. AM/PM dropdowns offer 15-minute choices and retain saved off-increment values. Unavailable days clear times; invalid forms preserve saved availability.
- Managers can filter the overview by All Employees, Driver, Insider, Shift Lead, or Manager; Manager includes Assistant and General Managers.
- Requests support inclusive date ranges, full days, or a partial-day interval repeated on each date. Acknowledgment is required. Overlapping pending/approved requests are rejected; adjacent intervals remain allowed.
- General Managers approve, deny, and reconsider processed requests. Optional denial reasons persist in employee history, dashboards, and the manager queue; approval clears an earlier denial reason. Submitted request reasons are restricted to the employee and General Managers; denial explanations are displayed in the manager queue.
- Approved requests conflicting with saved draft/published assignments are reported for correction. Approval does not silently rewrite a posted schedule.

## Scheduling, coverage, and publication

- Weeks are Monday-based. The editor uses day tabs, individual shift bars, exact-minute sliders, position selection, and optional manager-coverage flags. The former weekly text editor has been removed; without JavaScript the saved draft remains readable.
- Starts run from 12:01 AM, with ends through midnight ending that date. Stored `00:00` ends mean minute 1440. Reversed/zero-length intervals and midnight starts are rejected; cross-date overnight shifts are not implemented. Durations use local wall-clock hours rather than payroll elapsed-time rules.
- Pointer dragging and ordinary arrow keys adjust in 15-minute steps. Shift/Alt arrows resize end/start; Ctrl gives one-minute steps. Split shifts are supported. Daily saved/live hours and weekly totals are shown separately.
- Server validation checks active status, position qualification, availability, approved time off, overlaps, and weekly maximums. Only availability can be overridden with a reason. Minimum/target/requested hours are goals rather than hard guarantees.
- Structured shift saves are atomic. Unchanged generated shifts retain their source; edited generated shifts become manual. Revision checks reject stale writes. Well-formed failed edits remain available for correction; unsaved-change guards cover navigation and other forms.
- Reusable weekday staffing blocks store times, category, and count. Applying a template explicitly replaces the chosen week's requirements while preserving shifts. Template edits do not retroactively alter applied weeks. Date-specific requirements support exceptions.
- Coverage splits time at requirement and shift boundaries. Overlapping demands add per category. Driver/Insider qualifications remain distinct; Shift Leads may fill Insider or Shift Lead positions. Explicit manager coverage requires an Assistant or General Manager and does not also count toward another category.
- Deterministic generation fills shortages while preserving all saved manual and generated shifts. Ranking considers minimum, target, and requested hours, assignment count, and hours. It reports unfilled periods and does not promise optimal allocation or publish automatically.
- Explicit publication validates saved assignments and atomically replaces `PublishedShift` snapshots, including role, position, and manager coverage. Draft edits stay private until republished. Employees see only their own published shifts; managers can view the team.
- Published-only PDF export uses ReportLab with landscape letter pages, seven dated columns, grouped staff, split shifts, positions, midnight labels, and page headings. Managers export the team; employees export only themselves. Shift Leads appear with Insiders. Missing/unpublished weeks return 404; responses use private/no-store caching. `STORE_NAME` configures the heading.

## Pending commit additions and migrations

Beyond the modified Python, template, JavaScript, CSS, and README files, the change set adds:

- `accounts/migrations/0012_employeeprofile_archived_name_and_more.py`: Shift Lead, clock fields, archived identity, and nullable login association.
- `scheduling/migrations/0004_staffingtemplateblock_and_more.py`: reusable templates, positions, manager coverage, and position backfills. Published positions derive from the saved published role.
- `timeoff/migrations/0004_timeoffrequest_denial_reason.py`: optional denial explanations.
- `scheduling/pdf.py` and the ReportLab runtime dependency.
- Shared account fields, account-action confirmation, password-change/success, and week/revision templates.
- `requirements-dev.txt` for local PDF verification dependencies.
- Implementation, browser-acceptance, and delivery documentation, including this current report.

Production settings and the migration-verification script already exist in HEAD; they are part of the completed project, not new code in this commit. Local tests, private context/reports, generated PDF output, dependencies, credentials, and databases remain outside the staged scope. Existing tracked test edits remain on disk and unstaged. The full local suite is therefore not reproducible from a fresh clone under the current exclusion policy.

## Verification rerun October 23, 2026

| Check | Result |
| --- | --- |
| `manage.py test --noinput` | 105 tests passed; 29.754 seconds reported by Django. |
| `npm.cmd test` | 13 model/DOM/editor tests passed; no skips. Run after Django generates the fictional HTML fixture. |
| `manage.py check` | No issues. |
| `manage.py makemigrations --check --dry-run` | No model/migration drift. |
| `manage.py migrate --check` | No unapplied migrations in the configured local database. |
| SQLite read-only integrity check | `ok`. |
| Working database before/after SHA-256 | Identical; the review did not change root `db.sqlite3`. |

The local suites exercise permissions, publication privacy, full-day boundaries, revisions, rollback, staffing/generation, account history, password changes, clock credentials, migrations, and PDF content. DOM geometry is simulated. Browser/device acceptance, a fresh PDF visual inspection, deployed-host checks, and representative workload testing were not performed in this review. The September report's earlier rendering/data-preservation evidence remains historical.

## Updated remaining plan

1. Complete `BROWSER_ACCEPTANCE.md` on desktop, tablet, and phone, including pointer/touch behavior, keyboard focus, sliders, account confirmations, request decisions, PDFs, and logout. Record screenshots and actual results.
2. Validate representative store staffing volumes, coverage shortages, generation runtime, query load, and manager usability. Evaluate optimization against demonstrated requirements; generation remains a heuristic.
3. Obtain client/instructor acceptance of role boundaries, retained account history, positions, manager coverage, and midnight behavior. Track resulting changes explicitly.
4. If CI or reproducible external verification is wanted, revisit the local-only test/Node-manifest policy before adding CI. Do not silently publish excluded files.
5. When hosting is selected, follow `DELIVERY.md`: configure secrets/hosts, persistent storage, HTTPS/static serving, backups/restoration, migrations, and deployment checks; repeat role/workflow and device acceptance against the deployed URL. Public hosting is still pending.
6. Review the staged changes and prepared message, then commit and push when requested. No commit, push, data reset, or deployment is part of this inspection/staging task.
