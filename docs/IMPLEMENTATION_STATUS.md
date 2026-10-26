# Implementation status and remaining plan

Updated October 25, 2026 with the confirmed coverage, assistant privacy, dashboard, password-recovery, and account-removal changes. General Manager overrides and manager-reviewed generation are intentional product decisions. Earlier verification runs are labeled below; the latest account-workflow result is recorded separately. The September 22 report records an earlier implementation session. No commit, push or deployment was performed for this update.

## Project structure and completed foundation

The project is a Django 6.0.4 application using server-rendered templates, plain JavaScript, CSS, and one canonical development database, root `db.sqlite3`. There is no JavaScript build step. Python 3.12 or newer is required by the pinned Django version. The configured local timezone is America/New_York.

| Component | Implemented responsibilities |
| --- | --- |
| `accounts/` | Authentication, automatic profiles, contact/requested-hour updates, application roles, password help/GM resets, confirmed deletion, password changes, and clock credentials. |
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
- Assistant staff-request queues show only approved/denied requests, including names, dates and partial-day times. Pending staff requests and their aggregate count, submitted reasons and denial explanations are hidden. Assistants retain normal employee access to their own requests, including pending statuses and denial explanations, through personal history and the dashboard.
- Self-service password changes use Django's current-password validation and retain the authenticated session.
- The login page's Forgot password? button opens a separate public help page directing the employee to contact their General Manager. General Managers reset another eligible account using Django's password confirmation/validation and hashing. Employees and Assistant Managers cannot reset staff passwords; only a superuser may reset another superuser. The actor's own row uses Change Password. A successful reset invalidates the target's previous sessions without ending the GM's session or changing clock credentials/status.
- Optional clock IDs require exactly four ASCII digits and preserve leading zeros. Numeric PINs are masked and hashed; blank edits keep the hash. Credentials are omitted from ordinary staff lists, editor payloads, schedules, PDFs, and profile admin forms. Sensitive PIN/password POST parameters are marked for error-report filtering.
- Delete is the account-removal action and requires the exact username on a CSRF-protected POST. Reset Password appears between Edit and Delete with the same plain-link styling. The former deactivation route and account-status controls are removed. Self-removal, self-demotion, removal of the last required administrator, and non-superuser management of a superuser are guarded.
- Deletion removes the login and clock credentials while retaining an archived profile/name, availability, shifts, and requests. Review attribution becomes null. Existing inactive status flags are preserved; archived/inactive draft assignments require correction before publication.
- Employee dashboards provide navigation, current-week publication status, recent request decisions, upcoming shifts, and publication updates. Manager dashboards provide tools and a website guide. The full weekly calendar remains on the Schedule page. Unused four-week schedule preparation, availability loading and the total schedule count were removed from the dashboard; a General Manager dashboard render now uses five database queries instead of eleven in the regression fixture, excluding authentication middleware queries.
- Visible logout forms use CSRF-protected POSTs and return to `/accounts/login/`.

## Availability and time off

- Employees save all seven days atomically. AM/PM dropdowns offer 15-minute choices and retain saved off-increment values. Unavailable days clear times; invalid forms preserve saved availability.
- Managers can filter the overview by All Employees, Driver, Insider, Shift Lead, or Manager; Manager includes Assistant and General Managers.
- Requests support inclusive date ranges, full days, or a partial-day interval repeated on each date. Acknowledgment is required. Overlapping pending/approved requests are rejected; adjacent intervals remain allowed.
- General Managers approve, deny, and reconsider processed requests. Optional denial reasons persist in personal history and dashboards and the General Manager queue; approval clears an earlier denial reason. Both submitted reasons and denial explanations are restricted to the requester and General Managers.
- Approved requests conflicting with saved draft/published assignments are reported for correction. Approval does not silently rewrite a posted schedule.

## Scheduling, coverage, and publication

- Weeks are Monday-based. The editor uses day tabs, individual shift bars, 15-minute sliders, position selection, and optional manager-coverage flags. The former weekly text editor has been removed; without JavaScript the saved draft remains readable.
- Starts run from 12:01 AM, with ends through midnight ending that date. Stored `00:00` ends mean minute 1440. Reversed/zero-length intervals and midnight starts are rejected; cross-date overnight shifts are not implemented. Durations use local wall-clock hours rather than payroll elapsed-time rules.
- Pointer dragging, sliders and arrow keys adjust in 15-minute steps. Shift/Alt arrows resize end/start; Ctrl does not enable one-minute changes. New/adjusted editor shifts last at least 15 minutes and start no earlier than 12:15 AM. Existing saved off-increment times are retained until adjusted. Split shifts are supported. Daily saved/live hours and weekly totals are shown separately.
- General Managers retain final scheduling control. A saved manual override reason permits exceptions to availability, approved time off, overlapping shifts and weekly maximums. Reasons stay attached to draft shifts for review. Overrides can satisfy coverage and be published. Availability/time-off exceptions require a reason on each affected shift; an overlap or weekly maximum exception also covers affected previously saved shifts. Active status, position qualifications and valid times remain mandatory. Generation never applies overrides. Minimum/target/requested hours are goals rather than hard guarantees.
- Structured shift saves are atomic. Unchanged generated shifts retain their source; edited generated shifts become manual. Revision checks reject stale writes. Well-formed failed edits remain available for correction; unsaved-change guards cover navigation and other forms.
- Reusable weekday staffing blocks store times, category, and count. Applying a template explicitly replaces the chosen week's requirements while preserving shifts. Template edits do not retroactively alter applied weeks. Date-specific requirements support exceptions.
- Coverage splits time at requirement and shift boundaries. Overlapping demands add per category. Reports and generation derive eligible roles from the Employee Profile model's position qualifications: Insiders, Shift Leads, Assistant Managers and General Managers can fill Insider requirements when assigned to that position. Drivers remain qualified only for Driver work; Shift Leads and both manager roles qualify for Shift Lead work. Explicit manager coverage requires an Assistant or General Manager and the flagged shift does not also count toward another category. Coverage counts each employee once per period/category.
- Generation is a starting point for manager review and correction. It fills whole staffing blocks, preserves saved manual/generated shifts and adds at most one generated shift per employee per day. Partially covered blocks are not split automatically. Ranking considers minimum, target and requested hours, assignment count and hours. Shortage warnings and manual correction/override tools are intentional; a weighted optimizer is outside the current scope. Generation never publishes automatically.
- Explicit publication validates saved assignments and atomically replaces `PublishedShift` snapshots, including role, position, and manager coverage. Draft edits stay private until republished. Employees see only their own published shifts; managers can view the team.
- Published-only PDF export uses ReportLab with landscape letter pages, seven dated columns, grouped staff, split shifts, positions, midnight labels, and page headings. Managers export the team; employees export only themselves. Shift Leads appear with Insiders. Missing/unpublished weeks return 404; responses use private/no-store caching. `STORE_NAME` configures the heading.

## Historical October 23 change inventory

Beyond the modified Python, template, JavaScript, CSS, and README files, the change set adds:

- `accounts/migrations/0012_employeeprofile_archived_name_and_more.py`: Shift Lead, clock fields, archived identity, and nullable login association.
- `scheduling/migrations/0004_staffingtemplateblock_and_more.py`: reusable templates, positions, manager coverage, and position backfills. Published positions derive from the saved published role.
- `timeoff/migrations/0004_timeoffrequest_denial_reason.py`: optional denial explanations.
- `scheduling/pdf.py` and the ReportLab runtime dependency.
- Shared account fields, account-action confirmation, password-change/success, and week/revision templates.
- `requirements-dev.txt` for local PDF verification dependencies.
- Implementation, browser-acceptance, and delivery documentation, including this current report.

Production settings and the migration-verification script already exist in HEAD; they are part of the completed project, not new code in this commit. Local tests, private context/reports, generated PDF output, dependencies, credentials, and databases remain outside the staged scope. Existing tracked test edits remain on disk and unstaged. The full local suite is therefore not reproducible from a fresh clone under the current exclusion policy.

## Historical verification October 23, 2026

| Check | Result |
| --- | --- |
| `manage.py test --noinput` | 105 tests passed; 29.754 seconds reported by Django. |
| `npm.cmd test` | 13 model/DOM/editor tests passed; no skips. Run after Django generates the fictional HTML fixture. |
| `manage.py check` | No issues. |
| `manage.py makemigrations --check --dry-run` | No model/migration drift. |
| `manage.py migrate --check` | No unapplied migrations in the configured local database. |
| SQLite read-only integrity check | `ok`. |
| Working database before/after SHA-256 | Identical; the review did not change root `db.sqlite3`. |

These are historical results from an earlier development checkout. The full 105-test suite, editor tests and Node manifests are absent from the current checkout, so the above test totals were not reproduced. DOM geometry was simulated. Browser/device acceptance, a fresh PDF visual inspection, deployed-host checks and representative workload testing remain pending.

## Earlier coverage/privacy verification October 25, 2026

- All 46 available Django tests passed using an isolated in-memory test database. The pre-change checkout had 33 tests. Added regressions reproduce the old manager/Insider coverage failure, assistant pending/reason exposure and unnecessary dashboard queries, and pass after the fixes.
- Coverage tests verify saved and generated Assistant/General Manager Insider assignments, preservation of saved work and separation of Manager/Insider/Driver categories.
- Privacy tests verify that assistant staff queues omit pending requests and both reason types, personal requests retain pending status and denial explanations, and assistants cannot decide staff requests. General Managers retain pending requests, reasons and decision controls.
- Dashboard tests verify a five-query General Manager view budget, retained personal shifts/publication links and updates, and role-specific pending counts.
- Override tests verify required reasons, persistence through generation/publication, availability/time-off/overlap/maximum exceptions and the remaining qualification/time restrictions. Generator whole-block and one-shift-per-day behavior remains covered.
- Django system checks, model/migration consistency and applied-migration checks pass. These changes require no database migration.
- Browser/device acceptance and editor JavaScript tests were not executed in this update. Test files remain subject to the existing local Git exclusions; this update does not change the publishing policy.

## Latest account-workflow verification October 25, 2026

- All **69 available Django tests** passed on an isolated test database, including **23 account tests**. New account tests cover password recovery/permissions/validation/sessions, confirmed deletion and retained history, CSRF and protected accounts, the removed deactivation endpoint returning 404, and rejection of forged account-status edits.
- Django system checks and model/migration consistency passed; `git diff --check` reported no whitespace errors. No database migration is required for these account changes.
- Targeted verification in the open Chrome tab confirmed **Edit · Reset Password · Delete**, identical plain-link styling for Reset Password and Delete, and navigation to the correct employee reset form. The GM's own row retains Change Password. Evidence: `.artifacts/browser-acceptance/account-actions-delete-only.jpg`.
- No live account was deleted and no password was changed through the browser during verification. Existing account statuses and employee records were preserved. Broader browser/device acceptance, PDF visual inspection, deployed-host checks, and representative workload testing remain pending.
- Six locally retained editor regression tests also passed during the documentation verification earlier on October 25. This does not reproduce the historical 13-test editor suite. Test publishing exclusions remain unchanged.

The current user and maintenance guides are [USER_DOCUMENTATION.md](USER_DOCUMENTATION.md) and [IT_DOCUMENTATION.md](IT_DOCUMENTATION.md). The earlier September report's deactivation instructions describe retired behavior and are not current operating instructions.

## Updated remaining plan

The subsequently authorized password-policy change adds 15–64-character passwords without composition requirements, shared five-attempt/15-minute account lockouts, successful-login counter resets, source throttling, and list-file integration. The owner then supplied `100k-most-used-passwords-NCSC.txt`; a byte-identical project copy is now enabled as the default blocklist. Migration `accounts.0013_loginthrottle` is required for throttling; enabling the list requires no additional migration. The owner also explicitly authorized wiping the local test database and restarting with a new superuser. See [PASSWORD_POLICY.md](PASSWORD_POLICY.md) for the current policy and setup; this later authorization supersedes the earlier inspection-only data-reset restriction below.

Verification: all **93 Django tests** passed, including 24 added password-policy/login-protection checks. A separate isolated file-backed SQLite test submitted eight concurrent authentication requests through independent connections and confirmed exactly five password checks and five recorded failures before lockout. Django system checks, migration consistency, and whitespace checks passed. The local database was migrated and flushed as requested, with zero users, employee profiles, schedules, requests, sessions, or throttle records remaining. No default credentials were created.

Subsequent blocklist verification: all **95 Django tests** passed, including rejection of valid-length listed passwords across all five password-setting forms and the superuser command, case-insensitive whole-password matches, and acceptance of unlisted passphrases. The enabled project copy matches the supplied file's SHA-256. No application data was changed for this blocklist update.

1. Complete `BROWSER_ACCEPTANCE.md` on desktop, tablet, and phone, including pointer/touch behavior, keyboard focus, sliders, account confirmations, request decisions, PDFs, and logout. Record screenshots and actual results.
2. Validate representative store staffing volumes, coverage shortages, generation runtime, query load and manager usability. Evaluate the intended manager review/correction workflow; a weighted optimizer is outside the current scope.
3. Obtain client/instructor acceptance of role boundaries, retained account history, positions, manager coverage, and midnight behavior. Track resulting changes explicitly.
4. If CI or reproducible external verification is wanted, revisit the local-only test/Node-manifest policy before adding CI. Do not silently publish excluded files.
5. When hosting is selected, follow `DELIVERY.md`: configure secrets/hosts, persistent storage, HTTPS/static serving, backups/restoration, migrations, and deployment checks; repeat role/workflow and device acceptance against the deployed URL. Public hosting is still pending.
6. Review the staged changes and prepared message, then commit and push when requested. No commit, push, data reset, or deployment is part of this inspection/staging task.
