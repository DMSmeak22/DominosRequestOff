# Scheduling improvements - September 22, 2026

Historical implementation record. See [the current status and remaining plan](IMPLEMENTATION_STATUS.md) for the latest review and [the updated browser walkthrough](BROWSER_ACCEPTANCE.md) for acceptance evidence and pending work. Counts, rendering results, and staging statements below refer to the September session.

The deactivation/reactivation instructions below describe retired functionality. As of October 25, Employee Management uses **Edit · Reset Password · Delete**; deactivation and account-status controls are removed. Follow [USER_DOCUMENTATION.md](USER_DOCUMENTATION.md) and [IT_DOCUMENTATION.md](IT_DOCUMENTATION.md) for the current password-help, reset, and deletion procedures.

Implemented in the existing Django 6.0.4 application. Existing data, migration history, published snapshots and local test/context work were retained. No accounts were deleted during implementation. No commit, push or deployment was performed.

## Account roles and access

| Stored role | Display | Application access | Staffing eligibility |
| --- | --- | --- | --- |
| `driver` | Driver | Employee | Driver |
| `insider` | Insider | Employee | Insider |
| `shift_lead` | Shift Lead | Employee; no manager permissions | Insider or Shift Lead, according to shift position |
| `assistant_man` | Assistant Manager | Existing manager overview/contact permissions, plus read-only drafts | Manager |
| `gen_man` | General Manager | Account administration, request decisions, schedule writes | Manager |

Django staff/superuser flags remain separate from application roles. A superuser uses a General Manager profile for the application's schedule-management pages, as before. Non-superusers cannot edit or remove superuser accounts. No existing higher-level application role was removed.

Assistant Managers can GET unpublished schedules and weekly hours, but every builder POST returns 403 before creating or changing anything. This includes forged save, delete, generate, coverage, template, publish and unpublish actions. There was no unpublish action in the existing application, and none was added. Request approval/denial remains General Manager-only, preserving existing restrictions; Assistant Managers retain request-status viewing.

The `ScheduledShift.position` and published snapshot position are separate from account roles. Choices are Driver, Insider and Shift Lead. Existing Driver/Insider qualifications remain distinct. Shift Leads can perform inside or lead work. Managers can label inside/lead work, but retain the original manager-category staffing eligibility. An explicit `manager_coverage` flag counts a manager assignment toward Manager requirements; it never counts the same person toward another simultaneous category. Only Assistant/General Managers qualify. Position selection never changes account permissions.

## Implemented workflows

- Profile links to Django's built-in password-change form, with current/new/confirmation fields, standard password validators, a success page and retained session. No existing password-recovery routes were removed.
- Denial reasons are optional, persisted and shown in the employee history, dashboard and manager queue. Approving clears the old denial reason. The queue allows General Managers to reconsider processed requests.
- Availability uses AM/PM dropdowns at the existing 15-minute increment. Existing off-increment saved times remain options. Server validation rejects arbitrary new off-increment values. Unavailable days clear times; reversed overnight intervals retain the existing rejection behavior.
- Availability overview defaults to All Employees. Driver, Insider, Shift Lead and Manager filters preserve the seven-day display. Manager includes Assistant and General Managers.
- Employee dashboard has a navigation box and View of the Week. Manager dashboard retains Welcome, Manager Tools, recent request status and upcoming shifts, with a Website Guide replacing the three old summary boxes. Links follow current permissions.
- Accounts are created with unique Django usernames; old numeric logins still work. Internal legacy employee identifiers remain for historical compatibility and are separate from the new time-clock ID.
- General Manager-only clock fields accept an optional exactly four-digit ASCII ID and a numeric PIN of 1-128 digits. Leading zeros are preserved. No prior PIN-length requirement existed; it is not assumed to be four digits. PINs are masked on entry and stored using Django password hashing, never plaintext or reversible encryption. They cannot be retrieved; blank edits retain the existing hash. No PIN or clock ID is included in ordinary employee lists, schedules, PDFs or editor payloads. PIN POST fields are marked sensitive, and neither value is exposed through profile admin forms.
- Separate Deactivate and Delete links lead to an ARE YOU SURE? page identifying the account, explaining effects and requiring the exact username on a CSRF-protected POST. Active accounts cannot be deactivated by a normal edit; inactive accounts can be reactivated there. Self-removal and removal of the last required administrator are rejected. General Managers cannot demote themselves or remove the final active General Manager.
- Delete removes the Django login and clock credentials but retains a detached employee profile with its archived display name, availability, draft/published shifts and requests. Review attribution to the deleted login becomes null. Inactive/archived draft assignments must be corrected before republishing. Deactivate retains the login record and all history but prevents sign-in. Reusing a deleted username creates a distinct new employee profile.

## Full-day sliders and reusable staffing

The slider interface is the only shift editor. The weekly text grid and its save parser were removed. The saved shift list, coverage report and weekly-hours table remain available, including the Assistant Manager read-only view.

Starts run from 12:01 AM (minute 1), with ends through midnight (minute 1440). Midnight is stored as `00:00` and means the end of the selected date. Zero duration, reversed times and midnight starts are rejected. Exact sliders and Ctrl+arrow keys use one-minute steps; timeline dragging and ordinary arrows use 15-minute steps. The existing app did not support shifts crossing into the following date; that behavior was not silently added. Availability still allows a whole-day midnight-to-midnight interval. Duration remains local wall-clock hours, not payroll elapsed-time accounting across daylight-saving transitions.

Employee names and the side panel display the selected day's sum of all shifts. Changes update totals without duplicating the edited shift. Live totals are explicitly marked as previews and the side panel also shows saved daily hours. Weekly totals stay in the bottom box. Revision checks reject stale writes, validation failures roll back the whole save, and well-formed invalid slider input is retained for correction. Unsaved-change protection guards other forms and navigation.

Reusable staffing blocks persist weekday, start/end, coverage category and count. General Managers can add/edit/remove blocks and explicitly apply the template to any chosen Monday-based week. Applying replaces only that week's requirements; it never replaces shifts. Existing date-specific requirements remain usable as exceptions. Editing a template does not retroactively change previously applied weeks.

Coverage uses a boundary sweep: overlapping blocks add their required counts per category and time segment. Existing shifts also split report periods so partial coverage is visible. Generation preserves all saved manual and generated assignments, fills shortages, respects qualifications, availability, approved time off, weekly maximums and overlaps, and reports unmet periods. Rerunning generation does not delete/recreate existing work. Generated work is an unpublished editable draft. The existing deterministic heuristic favors minimum/target/requested hour goals; it does not promise an optimal schedule. Minimum/target/requested hours are goals, maximum hours are hard limits.

## Published PDF

The posted schedule has a Print / Download action. Managers receive the published team; employees receive only their own published shifts, matching existing HTML visibility even if `scope=all` is forged. Missing/unpublished weeks return 404. Draft data and clock credentials are excluded; responses are private and not cached.

Landscape US Letter pages contain employee rows, seven dated weekday columns, store name (`STORE_NAME`, default Domino's), week range, multiple shifts per cell, positions and end-of-day midnight labels. Manager, Insider and Driver sections repeat their headings across pages. Shift Leads appear once in Insiders, with their account title and actual shift positions displayed. All active employees, including unscheduled Shift Leads, receive a row; archived/inactive employees with published shifts remain included. Empty cells use `-`.

`output/pdf/sample-published-team-schedule.pdf` contains only fictional employees. Its five rendered pages were visually inspected: repeated headings, readable times/positions, margins, section grouping and multiple shifts were verified without clipped or overlapping text.

## Migrations and setup

Three forward migrations were added and applied to this checkout's root `db.sqlite3`:

- `accounts.0012_employeeprofile_archived_name_and_more`: Shift Lead, clock fields, archived name, nullable login association for retained history.
- `scheduling.0004_staffingtemplateblock_and_more`: reusable template, draft/published position and manager-coverage fields, category choices, data backfill. Draft positions use account roles; published positions use the saved published role rather than the current account role.
- `timeoff.0004_timeoffrequest_denial_reason`: optional reason; existing requests remain valid.

Dependencies were installed in the existing virtual environment. Other checkouts should run:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe manage.py migrate
```

For local test/PDF verification, install `requirements-dev.txt`, run Django tests first to create the current fictional HTML fixture, then `npm.cmd test`. No Node build is required for the app. Existing Git exclusions for local test files remain in place; no files were staged.

## Production-facing wording

Visible pages use task-focused headings and instructions. Version-history notes, framework terminology and credential-storage implementation details were removed from the interface. Sign-in help directs employees to a General Manager, and the home page provides concise getting-started steps. Detailed implementation decisions remain in this document.

## Verification and limitations

- 105 Django tests passed, including migration backfills, permissions, password change, clock fields, deletion/history, full-day boundaries, additive templates and published PDF privacy.
- 13 JavaScript/model/DOM tests passed, including daily/weekly totals, full-day sliders, position persistence, pointer/keyboard edits, unsaved guards and actual Django-rendered HTML. No tests skipped.
- Final copy review: 30 relevant Django tests and all 13 JavaScript/DOM tests passed after the wording cleanup.
- Django checks and migration consistency checks pass.
- The migrations were rehearsed in memory using a read-only copy of current database contents, then applied to the canonical database. Before/after hashes of every original business-data column matched: 9 users, 8 profiles, 21 availability records and 6 requests were preserved. No schedules existed in the working database. SQLite integrity check passed. Only root `db.sqlite3` is retained and only `default` is configured.
- Browser/device visual inspection remains blocked: computer-use reported no connected browser, and opening the in-app browser returned `Browser is not available: iab`. DOM tests simulate geometry and do not establish actual desktop/mobile layout or touch acceptance. Connect a browser to complete that walkthrough; no real account credentials or records were changed for QA.
- No public deployment or real-store performance/optimization acceptance was performed.
