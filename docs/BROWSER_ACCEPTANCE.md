# Browser acceptance walkthrough

Updated October 25, 2026 for coverage, assistant privacy, dashboard behavior, password recovery, and deletion-only account management. Status: **targeted account-page verification completed; full browser/device acceptance pending**. Chrome screenshots were collected for the account-action layout described below. Earlier attempts lacked a connected browser; that historical limitation does not describe the latest verification.

## Automated evidence

The latest October 25 local run passes all 69 available Django tests, system checks, and model/migration consistency. Coverage includes password recovery, confirmed deletion and removal of status controls, manager/Insider assignments, assistant staff-request privacy and personal access, dashboard query limits, overrides and publication/PDF behavior. The earlier October 25 run also checked applied migrations. The October 23 report's 105 Django tests and 13 editor tests are historical; the full suites and Node manifests are absent here. Tests remain subject to the existing local Git exclusions. Automated responses do not establish visual or touch acceptance. See `IMPLEMENTATION_STATUS.md` for scope and limitations.

Targeted Chrome verification on October 25 confirmed that Employee Management shows **Edit · Reset Password · Delete**, with matching plain-link styles and no Deactivate control, and that Reset Password opens the intended employee form. Evidence is saved locally at `.artifacts/browser-acceptance/account-actions-delete-only.jpg`. No live account was deleted or password changed during that browser check. The full walkthrough and device acceptance below remain pending.

## Local setup

Reuse root `db.sqlite3` and existing environment/accounts where possible. Do not reset data or create extra verification databases for this walkthrough. Create only fictional staff as needed through authorized account workflows.

```powershell
.\.venv\Scripts\python.exe manage.py migrate --check
.\.venv\Scripts\python.exe manage.py runserver 127.0.0.1:8000 --noreload
```

If setup is incomplete, follow README.md for dependencies, migrations, and initial superuser creation. A Django superuser still needs a General Manager employee profile for application management pages. Use a future week consistently, with fictional Driver, Insider, Shift Lead, Assistant Manager, and General Manager accounts. Set suitable availability and hour limits for test shifts.

## Editor interactions

1. Switch among all seven day tabs using mouse and Left/Right/Home/End keys. Verify unsaved shifts remain present.
2. Drag/resize bars in 15-minute increments. Test Shift+Arrow for the end and Alt+Arrow for the start. Ctrl must not enable one-minute changes. New/adjusted shifts start at 12:15 AM or later, last at least 15 minutes and end by midnight. Existing saved off-increment values remain unchanged until adjusted.
3. Use 15-minute sliders. Check labels, focus, daily live/saved totals, and weekly totals. Add/remove split shifts and change qualified positions.
4. Confirm overlap, approved time off, unavailable periods, qualification and maximum-hour feedback. A required saved reason permits General Manager exceptions to availability, approved time off, overlaps and maximum hours; saved exceptions count toward coverage and can be published. Active status, qualifications and valid times remain mandatory. Generation applies no overrides; pending requests remain notices in the General Manager editor.
5. Change a draft, then attempt template/coverage actions, generation, publication, or week navigation. Verify unsaved-change guards and intentional discard behavior.
6. Open a week in two sessions; save in one, then confirm the other rejects a stale revision. Invalid saves must preserve the stored draft and retain well-formed edits.
7. Disable JavaScript: the saved list remains readable and Save Draft is disabled. There is no weekly text-editor fallback.
8. At phone/tablet sizes verify usable sliders/handles, keyboard alternatives, internal timeline scrolling, and no page-wide overflow. Distinguish emulated touch from physical-device testing.

## Walkthrough and screenshot evidence

Use desktop (1440 x 900), tablet (768 x 1024), and phone (390 x 844) viewports. Record browser, viewport/device, date, result, and reproduction details. Save screenshots locally under `.artifacts/browser-acceptance/`. Every row remains pending until executed.

| Step | Role/page | Action and expected result |
| --- | --- | --- |
| 01 | Signed out, login | Check invalid credentials and protected-page redirects. Help directs employees to a General Manager. |
| 02 | Employee, dashboard/profile | Update contact/requested hours; verify navigation, publication, upcoming shifts and decisions. Open the Schedule page for the full weekly calendar. Manager-only tools are absent. |
| 03 | Employee/General Manager, password/logout | From login open Forgot password? and verify a separate help page directs the user to their GM. Use the GM Employee Management Reset Password link to open a fictional employee's form; complete an authorized test reset to check password rules/mismatch errors, old login/session invalidation, new login, GM session retention, unchanged clock credentials/inactive status, and hidden/rejected assistant controls. Non-superuser GMs cannot reset superusers; self-reset uses Change Password. Check current-password validation, session retention after self-change, and visible POST logout returning to login. |
| 04 | Employee, availability | Save AM/PM dropdown values and midnight ends. Check unavailable clearing, retained saved off-increment options, and atomic invalid submissions. |
| 05 | Employee, time off | Submit acknowledged full/partial-day ranges. Check adjacent/overlapping requests and midnight labels. |
| 06 | General Manager, queue | Approve/deny/reconsider; check denial reasons in history/dashboard and clearing on approval. Conflicts must not silently alter publications. |
| 07 | Assistant Manager, drafts/queue | Read drafts, coverage and hours. No mutation controls; forged POSTs rejected. Staff queue shows approved/denied names, dates and partial-day times only; pending requests and submitted/denial reasons are hidden. Dashboard omits the pending staff count. My Requests and personal dashboard retain own pending statuses and denial explanations. |
| 08 | Shift Lead | Ordinary employee access; Insider/Shift Lead positions without manager coverage. |
| 09 | General Manager, staff/overview | Filter roles; Manager includes both manager roles. Create/edit fictional accounts; check clock ID leading zeros, masked PINs, and no credentials in lists. |
| 10 | General Manager, account actions | Verify Edit · Reset Password · Delete uses matching plain-link styles with no Deactivate control. Account edits have no status toggle and the removed deactivation endpoint returns 404. On fictional expendable accounts check exact-username deletion confirmation, retained history, and self/last-administrator guards. |
| 11 | General Manager, builder | Save 9:30 AM-noon and 9:00 PM-midnight split shifts: 5.5 daily hours. Separately save a 12:15 AM start with valid availability/hour limits. |
| 12 | General Manager, boundaries | Zero-duration, midnight-start and reversed 9:00 PM-1:00 AM intervals cannot save. Approved 10:00 PM-midnight time off prevents overlapping saves without a manual reason; a reason permits the exception. 9:00 PM-10:00 PM is adjacent. |
| 13 | General Manager, staffing | Apply overlapping weekday blocks and check additive demand. Assign each manager type to an Insider shift and verify it fills Insider demand. A shift flagged for Manager coverage must not also fill Insider demand. Applying replaces requirements only; later template edits do not alter applied weeks. |
| 14 | General Manager, generation | Existing manual/generated shifts remain; reruns avoid duplicates. Verify managers can generate into Insider positions. Whole blocks and at most one generated shift per employee/day remain intentional; review shortages, make manual corrections or justified overrides, then explicitly publish. |
| 15 | General Manager, publication | Publish the saved draft. Later draft edits stay private until republished. |
| 16 | Employee/manager, schedule | Own-only versus team visibility, week navigation, positions, split shifts, and Sunday midnight. |
| 17 | Employee/manager, PDF | Own-only versus team, published-only data, Shift Leads with Insiders, active unscheduled rows, archived published staff, repeated headings, and readable print layout. |
| 18 | All relevant pages | At each viewport check labels/errors, focus order, reachable controls, contained table scrolling, and no page-wide overflow. |

Capture full-page screenshots for relevant pages/viewports and focused validation, midnight, and PDF evidence. Record actual outcomes rather than inferring them from automated tests. Client/instructor approval, representative store workloads, and deployed-site acceptance remain separate pending work.
