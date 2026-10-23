# Browser acceptance walkthrough

Updated October 23, 2026 to match the current implementation. Status: **pending visual execution**. This review did not execute browser/device acceptance or collect new screenshots. Earlier attempts lacked a connected browser; that historical limitation is not a current browser-availability check.

## Automated evidence

The October 23 development checkout passed 105 Django tests, 13 editor/model/DOM tests, system checks, migration consistency, and the applied-migration check. SQLite integrity was `ok`, and the working database's SHA-256 was unchanged. The full suites and Node manifests are local-only under the existing Git policy. DOM tests simulate geometry; they do not establish visual or touch acceptance. See `IMPLEMENTATION_STATUS.md` for scope and limitations.

## Local setup

Reuse root `db.sqlite3` and existing environment/accounts where possible. Do not reset data or create extra verification databases for this walkthrough. Create only fictional staff as needed through authorized account workflows.

```powershell
.\.venv\Scripts\python.exe manage.py migrate --check
.\.venv\Scripts\python.exe manage.py runserver 127.0.0.1:8000 --noreload
```

If setup is incomplete, follow README.md for dependencies, migrations, and initial superuser creation. A Django superuser still needs a General Manager employee profile for application management pages. Use a future week consistently, with fictional Driver, Insider, Shift Lead, Assistant Manager, and General Manager accounts. Set suitable availability and hour limits for test shifts.

## Editor interactions

1. Switch among all seven day tabs using mouse and Left/Right/Home/End keys. Verify unsaved shifts remain present.
2. Drag/resize bars in 15-minute increments. Test Shift+Arrow for the end, Alt+Arrow for the start, and Ctrl for one-minute changes. Check clamping at 12:01 AM and end-of-day midnight.
3. Use exact-minute sliders. Check labels, focus, daily live/saved totals, and weekly totals. Add/remove split shifts and change qualified positions.
4. Confirm overlap, approved time off, unavailable periods, qualification, and maximum-hour feedback. A reason can override availability only; pending requests remain notices.
5. Change a draft, then attempt template/coverage actions, generation, publication, or week navigation. Verify unsaved-change guards and intentional discard behavior.
6. Open a week in two sessions; save in one, then confirm the other rejects a stale revision. Invalid saves must preserve the stored draft and retain well-formed edits.
7. Disable JavaScript: the saved list remains readable and Save Draft is disabled. There is no weekly text-editor fallback.
8. At phone/tablet sizes verify usable sliders/handles, keyboard alternatives, internal timeline scrolling, and no page-wide overflow. Distinguish emulated touch from physical-device testing.

## Walkthrough and screenshot evidence

Use desktop (1440 x 900), tablet (768 x 1024), and phone (390 x 844) viewports. Record browser, viewport/device, date, result, and reproduction details. Save screenshots locally under `.artifacts/browser-acceptance/`. Every row remains pending until executed.

| Step | Role/page | Action and expected result |
| --- | --- | --- |
| 01 | Signed out, login | Check invalid credentials and protected-page redirects. Help directs employees to a General Manager. |
| 02 | Employee, dashboard/profile | Update contact/requested hours; verify navigation, publication, upcoming shifts, and decisions. Manager-only tools are absent. |
| 03 | Employee, password/logout | Check current-password validation, mismatch errors, session retention after change, and visible POST logout returning to login. |
| 04 | Employee, availability | Save AM/PM dropdown values and midnight ends. Check unavailable clearing, retained saved off-increment options, and atomic invalid submissions. |
| 05 | Employee, time off | Submit acknowledged full/partial-day ranges. Check adjacent/overlapping requests and midnight labels. |
| 06 | General Manager, queue | Approve/deny/reconsider; check denial reasons in history/dashboard and clearing on approval. Conflicts must not silently alter publications. |
| 07 | Assistant Manager, drafts/queue | Read drafts, coverage, and hours. No mutation controls; forged POSTs rejected. Submitted request reasons hidden; manager denial explanations visible. |
| 08 | Shift Lead | Ordinary employee access; Insider/Shift Lead positions without manager coverage. |
| 09 | General Manager, staff/overview | Filter roles; Manager includes both manager roles. Create/edit fictional accounts; check clock ID leading zeros, masked PINs, and no credentials in lists. |
| 10 | General Manager, account actions | On fictional expendable accounts check exact-username confirmation, deactivate/reactivate, retained deletion history, and self/last-administrator guards. |
| 11 | General Manager, builder | Save 9:30 AM-noon and 9:00 PM-midnight split shifts: 5.5 daily hours. Separately save a 12:01 AM start with valid availability/hour limits. |
| 12 | General Manager, boundaries | Zero-duration, midnight-start, and reversed 9:00 PM-1:00 AM intervals cannot save. Approved 10:00 PM-midnight time off blocks overlaps; 9:00 PM-10:00 PM is adjacent. |
| 13 | General Manager, staffing | Apply overlapping weekday blocks and check additive demand. Applying replaces requirements only; later template edits do not alter applied weeks. |
| 14 | General Manager, generation | Existing manual/generated shifts remain; reruns avoid duplicates. Inspect shortages/goals; generation does not publish. |
| 15 | General Manager, publication | Publish the saved draft. Later draft edits stay private until republished. |
| 16 | Employee/manager, schedule | Own-only versus team visibility, week navigation, positions, split shifts, and Sunday midnight. |
| 17 | Employee/manager, PDF | Own-only versus team, published-only data, Shift Leads with Insiders, active unscheduled rows, archived published staff, repeated headings, and readable print layout. |
| 18 | All relevant pages | At each viewport check labels/errors, focus order, reachable controls, contained table scrolling, and no page-wide overflow. |

Capture full-page screenshots for relevant pages/viewports and focused validation, midnight, and PDF evidence. Record actual outcomes rather than inferring them from automated tests. Client/instructor approval, representative store workloads, and deployed-site acceptance remain separate pending work.
