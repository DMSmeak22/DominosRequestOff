# User documentation

Domino's Employee Availability and Schedule Builder

Final documentation updated October 26, 2026, including employee cover positions and shift coverage counting.

This guide explains how employees and managers use the website, solve common problems, and get account help. Ask your General Manager for the correct website address and support contacts. A public website address and named support contacts have not been recorded in this project.

## Contents

- [Getting started](#getting-started)
- [What each role can do](#what-each-role-can-do)
- [Your profile and password](#your-profile-and-password)
- [Your weekly availability](#your-weekly-availability)
- [Requesting time off](#requesting-time-off)
- [Viewing your schedule and PDF](#viewing-your-schedule-and-pdf)
- [Manager workflows](#manager-workflows)
- [Common problems](#common-problems)
- [Account fixes and support](#account-fixes-and-support)

## Getting started

1. Obtain your website address, username, and initial password through your General Manager's approved process. Employees cannot register their own accounts on this website.
2. Open the website and select the login page. Enter your **username and website password**. Your time-clock ID and PIN are separate credentials.
3. On the Dashboard, open **Complete your profile** or **Profile**. Check your contact information and requested weekly hours, then select **Save Profile**.
4. Open **Change password** from your profile to replace your initial password if appropriate.
5. Set **My Availability**, submit any time-off requests, and check **My Schedule** for posted shifts.
6. Use **Log Out** when finished, especially on a shared device.

The Dashboard summarizes recent personal request decisions and upcoming published shifts. Open the schedule page for the complete week. Everyone has a Navigation box with personal profile, availability, request, and posted-schedule links. Managers also have Manager Tools with staff links, Weekly Hours, and explanations of each management tool.

The website uses the store's configured time zone, currently **America/New_York**. Weeks run Monday through Sunday. Use the store's dates and times when entering availability or reviewing shifts.

## What each role can do

Insiders, Drivers, and Shift Leads have employee website access. A Shift Lead's scheduling qualification does not grant manager website permissions.

| Action | Employee | Assistant Manager | General Manager |
| --- | --- | --- | --- |
| Update own profile, password, requested hours, and availability | Yes | Yes | Yes |
| Submit and view own time-off requests and explanations | Yes | Yes | Yes |
| View own published schedule and download a PDF | Yes | Yes | Yes |
| View published staff schedules and team PDFs | No | Yes | Yes |
| View active staff availability and unpublished drafts/hours | No | Yes | Yes |
| Edit ordinary employee contact details | No | Yes, with restrictions | Yes |
| View approved/denied staff request names, dates, and times | No | Yes | Yes |
| View other employees' pending requests or submitted/denial reasons | No | No | Yes |
| Approve, deny, or reconsider requests | No | No | Yes |
| Create accounts; manage roles, hour limits, and clock credentials | No | No | Yes |
| Reset another eligible employee's website password | No | No | Yes |
| Delete accounts | No | No | Yes |
| Edit/generate drafts, manage staffing requirements, and publish | No | No | Yes |

Employees see only their own requests and schedules. Assistant Managers retain access to their own pending requests and explanations through **Request Off and Decisions** in Navigation and the personal Dashboard. Their staff Request Queue shows decisions without private reasons or staff pending requests.

Some administrative accounts have additional protection. A General Manager without Django superuser access cannot edit a superuser account. Ask the designated administrator to handle that account.

## Your profile and password

Website passwords must contain **15–64 characters**. Spaces and Unicode are allowed; uppercase letters, numbers, and symbols are optional. You can paste from a password manager. Passwords found in the supplied common-password blocklist are rejected; choose a different password or a longer passphrase if you receive that error.

Five incorrect sign-in attempts lock your account for **15 minutes**. Wait for the lockout to expire or ask your General Manager to verify your identity and reset your password. A successful sign-in resets your incorrect-attempt count. Repeated failures across different accounts can also temporarily block a shared network. See [Password policy](PASSWORD_POLICY.md) for details.

Open **Edit Profile** in the Dashboard's Navigation box.

You can update your preferred name, phone number, email address, and requested weekly hours. Select **Save Profile** and check the success message. Requested hours express your preference; they do not guarantee that many scheduled hours. A General Manager controls the separate minimum, target, and maximum scheduling limits.

To change a known password:

1. Open your profile and select **Change password**.
2. Enter your current password, the new password, and its confirmation.
3. Submit the form. Correct any password-validation errors and wait for confirmation.
4. Use the new password for your next login.

You cannot change your username or role through your personal profile. If you forgot your password, select **Forgot password?** on the login page. A separate Password help page explains that you must contact your General Manager (GM), who can verify your account and reset your password. There is no automated email password-reset process. See [Account fixes and support](#account-fixes-and-support) if you cannot sign in.

## Your weekly availability

Availability describes the recurring hours you can work each weekday. It is separate from a request for particular dates off.

1. Open **My Availability**.
2. For each day you can work, select **Is available** and choose both a start and end time.
3. For a day you cannot work, clear **Is available**. Saving clears that day's stored times.
4. Select **Save Availability**. All seven days must be valid before the update is saved.

The dropdowns normally use 15-minute increments and explicit AM/PM labels. An older saved time between increments remains available as a choice. An available day needs a complete, positive interval.

An end of **12:00 AM (end of day)** means midnight at the end of that weekday. For example, Monday 5:00 PM–12:00 AM means Monday evening through Monday's closing midnight. An availability window of 12:00 AM–12:00 AM represents the whole day.

Changing availability does not automatically rewrite an existing draft or posted schedule. Tell your General Manager about changes that affect already assigned shifts.

## Requesting time off

1. Open **Request Off and Decisions** in the Dashboard's Navigation box.
2. Choose a start date of today or later. Leave the end date blank for one day, or select the last date of an inclusive range.
3. Leave **Full day off** selected for whole days. For partial days, clear it and enter start/end times with AM or PM.
4. Add a reason if needed and select the acknowledgment that approval is not guaranteed.
5. Select **Submit Request** and check **Your Request History**.

For a partial-day range, the same time window applies on every included date. For example, requesting Monday through Wednesday, 2:00 PM–5:00 PM, requests those three afternoon periods.

| Status | Meaning and next step |
| --- | --- |
| Pending | Submitted for a General Manager's decision; check back or discuss urgent needs directly. |
| Approved | A General Manager approved the request. Confirm any affected posted shifts with them. |
| Denied | The request was declined. Read the denial explanation if one was entered, then contact the General Manager with questions. |

Overlapping pending or approved requests are rejected. Adjacent partial-day periods that do not overlap are allowed. The employee page has no request-edit or cancellation controls; ask your General Manager to resolve a mistake or changed plan.

Approving time off does not remove a posted shift automatically. General Managers must correct affected draft shifts and republish, or record an appropriate scheduling exception. Do not assume a shift disappeared because a request was approved.

## Viewing your schedule and PDF

1. Open **My Schedule** or **My Posted Schedule**.
2. Use **Previous week**, **Current week**, **Next week**, or the **Week containing** date selector and **View Week**.
3. Read the daily calendar or the shift list, including the position and any manager-coverage designation.
4. If the week is published, select **Print / Download My Schedule PDF**. Open the downloaded file to print it.

Only published shifts appear here. **No schedule has been published for this week** means a posted version is unavailable; it does not necessarily mean no draft exists. **No shifts** means no published shifts for the selected day and viewing scope.

Managers can open **Staff Schedule** or **Published Staff Schedule**. The PDF action for a manager downloads the **team** schedule, including when the manager is viewing their personal schedule page. Other employees receive only their own published rows. Keep downloaded staff schedules within the store's approved sharing process.

The published timestamp tells you when the posted version was last shared. Draft changes appear only after a General Manager republishes. A PDF already downloaded will not update; download a fresh copy after changes.

Midnight ends the listed date. Sunday 9:00 PM–midnight belongs to Sunday's week. Cross-date shifts such as 9:00 PM–1:00 AM cannot be entered as one shift; ask the General Manager how the work should be represented on separate dated days.

## Manager workflows

### Review availability and hours

Open **Availability Overview** from Manager Tools. Select an employee type and **Filter Employees**. The Manager filter includes both Assistant and General Managers. The overview lists active staff, availability, requested hours, and scheduling hour limits.

Open **Schedule Builder** or **View Draft Schedules**, load the appropriate week, and expand **Weekly hours** to compare assignments with employee goals. Assistant Managers can inspect drafts, saved coverage, and hours without modifying them.

### Create or update an employee account

General Managers can open **Employee Management** and select **Create Employee Account**. Enter the username, initial password and confirmation, role, and applicable contact/clock details, then select **Create Employee**. Provide the employee their login details through the store's approved process.

Use **Edit** to correct existing records. Keep minimum hours less than or equal to target hours, and target hours less than or equal to maximum hours. Assistant Managers can use **Edit details** only for ordinary non-manager accounts without protected administrator privileges.

General Managers can check **Driver**, **Insider**, or **Shift Lead** under **Able to cover** on Create/Edit Employee to qualify any employee for additional shift positions. Save the account, then select that position under **Position for this shift** in Schedule Builder. For example, a Shift Lead with Driver checked can work a Driver shift, which counts toward Driver coverage issues. Primary-role qualifications remain included, and account access stays based on the primary role. Generation also uses these additional qualifications. Unchecking an additional qualification makes saved drafts using it require correction; existing published schedules remain unchanged until republished.

For another eligible employee, the actions appear as **Edit · Reset Password · Delete**, all as matching text links. Your own row shows **Edit · Change Password**. Protected superuser accounts show **Superuser only** when your account lacks the required administrator privileges.

Time-clock IDs are optional and must contain exactly four digits, including leading zeros. PINs contain digits and are stored as hashes: the current PIN cannot be displayed. Leaving the PIN blank on an edit preserves it; entering a new PIN replaces it. These fields do not change the website login password.

Account deactivation and reactivation are no longer offered in Employee Management or account-edit forms. If an existing account is already inactive, contact the designated administrator through your General Manager; resetting its password does not change its sign-in status.

### Delete an employee account

1. Open **Employee Management** and find the employee by username.
2. Select **Delete** at the end of that employee's action links.
3. Review the named account and the explanation of retained records on the **Delete account** confirmation page.
4. Type the account's exact username and select **Delete account**, or select **Cancel** to leave the account unchanged.
5. Review and reassign any remaining draft shifts before publishing the affected weeks.

Deletion permanently removes the login and clock credentials while retaining the archived profile/name, availability, shifts, and request history. Review attribution to the deleted login is cleared. It is not a way to reset a password, and deleted accounts cannot be restored through the website. Creating another account with the same username does not reconnect the old history.

The system prevents removing your own administrative access or the final active General Manager/superuser. Contact the authorized administrator if a legitimate staffing change encounters these protections.

### Reset an employee's forgotten password

1. Verify the employee's identity through the store's established process.
2. Open **Employee Management**, find the correct employee, and select the **Reset Password** link between **Edit** and **Delete**.
3. Check the username on the reset page. Enter and confirm a replacement website password that satisfies the displayed password rules.
4. Select **Reset Password**. Validation errors leave the old password unchanged; a successful reset returns to Employee Management with a confirmation message.
5. Give the replacement password to the employee through the approved store process. Ask them to sign in, open **Profile**, and select **Change password** to choose their own password.

This action replaces the website password; it does not reveal the old password, change the time-clock PIN, or alter account login eligibility. The employee's previous login sessions will require a fresh sign-in. Changing the password again after recovery is an employee action, not an automatically enforced first-login step.

For your own account, the row provides **Change Password**, which requires your current password. If you have forgotten it, ask another authorized General Manager or the designated administrator for help. Only a General Manager with Django superuser access can reset another superuser's password. Assistant Managers and ordinary employees do not receive employee password-reset controls.

### Review time-off requests

General Managers open **Request Queue**, inspect the pending request, and select **Approve** or enter an optional denial reason and select **Deny**. Processed requests also have decision controls so a General Manager can reconsider them. Approval clears a previous denial explanation.

Review **Schedule corrections needed** for approved requests that overlap draft or published shifts. Open the relevant week, correct the draft, save, and republish as necessary. Assistant Managers can view approved/denied staff dates and times but cannot make decisions or read private reasons.

### Build and publish a week

1. Open **Schedule Builder**, choose **Week containing**, and select **Load Week**. Check the displayed week before making changes.
2. Expand **Reusable staffing template** to add usual weekday blocks: day, time window, coverage category, and employee count. Select **Save Template Block** for each block.
3. Select **Apply Template to This Week** to replace the selected week's requirements. Existing shifts remain. Template edits affect a week only when explicitly applied again.
4. Expand **Weekly requirements** to add, edit, or remove requirements for this week only. Use weekday buttons to review each day's blocks. Overlapping requirements add together.
5. Optionally select **Generate Draft**. It fills whole staffing blocks while preserving all saved shifts. It does not publish. Review warnings and make manual corrections where necessary.
6. Select a weekday tab, employee, and shift bar. Add/remove shifts or adjust times using dragging, the side-panel sliders, or the keyboard. Select the position the employee will perform.
7. For an Assistant or General Manager filling a Manager staffing requirement, select **Count toward manager coverage**. That shift then counts toward Manager coverage instead of Insider or Shift Lead coverage. Selecting Driver clears manager coverage and counts the shift only as Driver.
8. Review the employee's daily hours, requests, and Draft checks. If a permitted manual exception is needed, enter a clear **Manual override reason** explaining the decision.
9. Select **Save Draft**. Review saved **Coverage issues**, **All coverage checks**, and **Weekly hours**. Correct remaining problems and save again.
10. Select **Publish Saved Draft** when the saved week is ready. Verify the posted staff schedule and download a fresh team PDF if needed.

Coverage requirements and employee hour goals help review the schedule; publication does not guarantee that every staffing shortage or target-hour shortfall has been resolved. The General Manager must review those reports before sharing the schedule.

### Editor controls and scheduling rules

| Control or rule | Behavior |
| --- | --- |
| Day tabs | Switch the displayed day without discarding the local preview. Arrow keys, Home, and End navigate focused tabs. |
| Shift bar | Click to select; drag its body to move, or its ends to resize. |
| Focused shift keyboard controls | Left/Right moves; Shift+Left/Right adjusts the end; Alt+Left/Right adjusts the start. Enter/Space opens the selected shift controls. |
| Side-panel sliders | Adjust start/end times in 15-minute increments. |
| Time boundaries | New/adjusted editor shifts start at 12:15 AM or later, last at least 15 minutes, and end by midnight. Older saved times remain until adjusted. |
| Split shifts | Multiple manually entered shifts per day are supported; check for overlaps. |
| Weekly totals | Assigned hours are wall-clock durations, not payroll calculations. Requested/minimum/target hours are goals. |
| Save versus preview | Unsaved changes stay in this browser page; saved coverage reflects the saved draft. Saving does not publish. |

Recorded manual reasons can permit exceptions to availability, approved time off, overlaps, and maximum weekly hours. Availability/time-off exceptions need a reason on each affected shift. Overlap/weekly-hour exceptions can also cover affected previously saved shifts. Active account status, position qualifications, and valid time boundaries remain required. Automatic generation does not use manual overrides for new candidates.

Generation adds at most one new shift per employee/day, and adds none for an employee already assigned that day. It does not split partially filled blocks automatically. Review warnings instead of assuming repeated generation will fill every gap.

### Clearing drafts and handling unsaved changes

**Clear Chosen Day** removes saved and preview draft shifts on the selected day. Requirements and published shifts remain. Unsaved edits on other days remain in the preview and need **Save Draft** to persist.

**Clear Schedule** removes the entire selected week's saved draft and discards its unsaved previews. Requirements, published shifts, and other weeks remain. These clear actions have no separate username-confirmation page; check the selected week/day before clicking. Recover an accidental draft removal by contacting your General Manager/IT maintainer; there is no draft undo button.

Save edits before generating, publishing, modifying requirements, or navigating to another week. The website warns about many unsaved changes, but closing a browser or device failure can still lose them. If another session changed the week, reload it and reconcile your edits rather than repeatedly submitting the stale page.

## Common problems

| Problem | What to do |
| --- | --- |
| Cannot sign in | Confirm the site address, username, Caps Lock, and website password. Use **Forgot password?** for the separate help page, then ask the General Manager to check account status and reset the password if needed. |
| A page says you lack permission | Return to the Dashboard and check whether the tool belongs to your role. Ask the General Manager to verify the account role. |
| Availability will not save | Check every available day has both times and a valid interval. All seven forms must pass before any save completes. |
| A time-off request is rejected | Check dates, partial-day times, acknowledgment, and existing pending/approved requests for overlap. Ask the General Manager about corrections. |
| An approved request still has a posted shift | Contact the General Manager; request approval does not automatically change the published schedule. |
| A shift is missing or looks outdated | Check the selected week and viewing scope, then ask whether the saved draft was published or republished. |
| Draft controls are unavailable | Assistant Manager drafts are read-only. General Managers should ensure JavaScript is enabled, reload, and report persistent failures. |
| Save fails after editing | Read Draft checks and the page error. A well-formed failed edit can remain as an unsaved preview; the previously saved draft is retained. |
| The week changed in another session | Reload the week, review the latest saved draft, and reapply necessary edits. Coordinate with other managers. |
| Generate Draft leaves gaps | Review qualifications, availability, approved time off, hour limits, existing assignments, and whole-block limits. The General Manager makes final corrections. |
| A PDF is unavailable or outdated | A week must be published. Download it again after republication; old files remain unchanged. |
| A form fails after a long idle period or login change | Reopen the page and sign in again if needed; reenter unsaved values. Report repeated failures with the exact message. |
| The website is unavailable | Tell the General Manager the address, time, and error. Use the store's agreed fallback for urgent scheduling decisions while IT investigates. |

On smaller screens, wide schedules and tables can scroll sideways within their panels. Use the sliders if dragging is difficult. Report controls you cannot reach or read, including the device/browser details.

## Account fixes and support

### Who to contact

| Need | First contact | Escalation or owner |
| --- | --- | --- |
| New account, unknown username, disabled account | General Manager | Authorized administrator/IT if the account cannot be corrected through Employee Management. |
| Forgotten website password | General Manager | After verifying identity, the GM uses **Reset Password** in Employee Management. Protected administrator accounts or unavailable GM access require an authorized administrator/IT maintainer. |
| Wrong contact details or requested hours | Update your profile; ask the General Manager if blocked | Assistant Managers can help with permitted ordinary-employee contact edits. |
| Wrong role, hour limits, or clock credentials | General Manager | Authorized administrator for protected accounts or persistent failures. |
| Time-off decisions, schedule mistakes, or exceptions | General Manager | IT investigates software faults; the General Manager decides staffing and request outcomes. |
| Broken page, repeated error, or unavailable site | General Manager, who coordinates the report | Designated IT maintainer; hosting administrator if hosting is involved. |
| Suspected exposure of another employee's private information | General Manager promptly | IT maintainer/authorized administrator handles investigation through the store's approved channel. |

There is no named help desk, support phone number, email address, or response-time commitment configured in this repository. The store owner should complete the following directory and share it with staff before rollout:

| Contact | Store-supplied details |
| --- | --- |
| Website address | To be supplied by the store. |
| General Manager and approved contact method | To be supplied by the store. |
| Backup manager/contact for an unavailable General Manager | To be supplied by the store. |
| IT maintainer and support channel | To be supplied by the project owner. |
| Urgent outage/fallback scheduling process | To be agreed by the store. |

### What to include in a support request

- Your username and role, plus a contact method for follow-up.
- The page or feature, selected week/date, and approximate time of the problem.
- The action you attempted, what you expected, and what actually happened.
- The exact error text and whether the issue repeats after reopening the page.
- Your device and browser; a screenshot with unrelated employee details hidden if useful.
- Whether the problem affects only your account or other users as well.

Never send your password, PIN, session cookies, or another employee's private request reason. Support should verify identity through the store's established process rather than ask for an existing password or PIN.

For technical maintenance procedures, authorized maintainers should use [IT_DOCUMENTATION.md](IT_DOCUMENTATION.md).
