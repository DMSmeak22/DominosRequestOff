# Rubric completion record

This final record converts the supplied rubric image into a Markdown requirement assessment for Dylan. The maximum remains **30 points**. Account inactivation has been removed from R01 following Dylan's October 26, 2026 instruction; this is the only deliberate requirement removal from the source rubric.

Updated October 26, 2026 after the requirement-by-requirement review and Dylan's instruction to record completed requirements. All 14 requirements are complete, for **30/30 self-assessed points (100%)**. R12 includes Dylan's confirmation that it is complete in his testing.

## Reading the assessment

Done `1` records a completed and checked requirement. Earned points are self-assessed, not instructor-awarded grades. The completion percentage is `total earned / 30 × 100`. R00 earns no points; its role separation is included in the completion review.

## Final rubric table

| ID | Requirement | Max points | Done 0 or 1 | Earned | Status | Evidence |
| --- | --- | ---: | --- | --- | --- | --- |
| R00 | Roles: general manager, assistant manager, employee. | 0 | 1 | 0 | Complete | Role definitions and server-side permission separation reviewed; relevant role tests passed. |
| R01 | General manager: create/update accounts; view/accept/deny time-off requests; create/update/share schedule; all other role tools. Inactivation removed by user instruction. | 2 | 1 | 2 | Complete | Account, request-decision, schedule/publication, PDF, and tool-access checks passed. Dylan confirmed his checks are complete. |
| R02 | Assistant manager: update permitted account details; view accepted/denied staff time-off requests without submitted or decision reasons; employee tools. | 2 | 1 | 2 | Complete | Contact edits, protected fields, personal tools, and request restrictions checked. Dylan confirmed the current accepted/denied-only display without reasons is complete. |
| R03 | Employee: submit availability and requested hours; submit time off; view published schedule; update contact information. | 2 | 1 | 2 | Complete | Seven targeted tests passed for submissions, persistence, validation, ownership, schedule privacy, and PDF visibility. |
| R04 | Employee dashboard: view schedule, options for submissions, and upcoming details. | 2 | 1 | 2 | Complete | Five targeted tests passed for navigation, personal shifts/requests, publication updates, and empty states. |
| R05 | Manager dashboard: schedule-building option, access to time-off requests and account details, and employee tools. | 2 | 1 | 2 | Complete | Four targeted tests passed for both manager roles and working links. Dylan confirmed functionality complete; dashboard reorganization is a future improvement. |
| R06 | Availability management page, as defined in the proposal. | 2 | 1 | 2 | Complete | Six targeted tests passed for seven-day saves, validation, retained values, midnight windows, and ownership. |
| R07 | Time-off request page for submission and status viewing, as defined in the proposal. | 2 | 1 | 2 | Complete | Seven targeted tests passed for full/partial-day ranges, history/decisions, invalid inputs, overlap handling, and access protection. |
| R08 | Schedule page with a weekly calendar view. | 2 | 1 | 2 | Complete | Seven targeted tests passed for calendar dates, navigation, split shifts/midnight, role visibility, publication handling, and PDF access. |
| R09 | Employee management page, as defined in the proposal and controlled by role. | 2 | 1 | 2 | Complete | Role-specific list/actions and direct access reviewed; seven additional tests passed for account protections, deletion/history, and reset sessions. |
| R10 | Time-off approval page for the general manager only. | 2 | 1 | 2 | Complete | Four additional tests passed for approval/denial reconsideration, reason clearing, General Manager-only decisions, protected submissions, and conflict reporting. |
| R11 | Availability overview page for all managers, as specified in the proposal. | 2 | 1 | 2 | Complete | Both manager roles, seven-day display, active-staff filtering, role filters, and employee/anonymous restrictions verified. |
| R12 | Automated schedule builder based on needed coverage and availability. | 5 | 1 | 5 | Complete | Generation/coverage/constraint checks passed, including time off, maximum hours, qualifications, saved-work preservation, and shortage reporting. Dylan confirmed complete in his own testing. |
| R13 | Validated and secured access. | 3 | 1 | 3 | Complete | Password policy/blocklist and login-protection tests passed; role, ownership, and CSRF checks reviewed throughout. System and migration checks passed. |
| Total | All 14 requirements complete; self-assessed points. | 30 | 1 | 30 | Complete | 100% of available points. Recorded October 26, 2026 with Dylan's authorization. |

All evidence above refers to the October 26, 2026 review and confirmations. Automated checks used isolated test databases. Test counts describe their individual review runs and should not be added together as a count of unique tests.

## Traceability and limits

The source image supplies the maximum points, not earned scores. The Earned column records the completed-work assessment from the review and Dylan's confirmations; it does not represent an instructor-awarded grade or derive completion from the historical progress narrative.

Rows referencing a proposal retain that wording because a separate proposal was not supplied. The [application README](../../README.md), [user documentation](../USER_DOCUMENTATION.md), and [IT documentation](../IT_DOCUMENTATION.md) describe the delivered behavior; they do not add new grading requirements.

The account-inactivation requirement is removed. Account deletion is not being added as a replacement grading requirement. Any review of existing deletion behavior is separate from this rubric change.

R02 reflects Dylan's confirmed interpretation: assistants see accepted/denied staff requests without reasons for either decision. The existing names, dates, partial-day times, and decision sections were accepted as complete. Assistants retain access to their own pending requests and personal explanations.

R10's approval actions remain General Manager-only. Assistants' limited read-only access to processed requests is covered by R02 and does not grant approval permission.

## Future improvement

Reorganize the manager dashboard, as requested by Dylan. Its current functionality satisfies R05; this improvement does not reduce the completion score. No dashboard implementation change is authorized by this tracker update.
