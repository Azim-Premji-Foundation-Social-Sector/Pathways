# Applications list

**Where:** Applications page (`/pathways/applications`), via `pathways.api.application.list_applications`.
**Who:** any staff (System) user. Candidates and Guests are refused.

## Behaviour
- Lists every application the user may read, newest first (up to 1000 rows). The page searches, filters and paginates in the browser.
- Rows come from `frappe.get_list("Application")`, so Role Permissions and the Application permission query apply. Committee members and tagged colleagues see only their own job openings' applications.
- Columns from linked records are added on the server for those rows only: candidate **name, email, mobile** (Candidate) and job **title, department** (Job Opening).

## Status filter and Change Status by role
- **Change Status** (bulk action) shows only to users with Write on Application (Role Permissions, read from `get_my_access` as `session.can('Application', 'write')`). Shortlisting / Selection Committee Members and Tagged Colleagues only read applications, so they do not see it. The server still checks each application in `bulk_set_application_status` (write permission + status blockers) and skips those the user cannot change.
- The **Statuses** filter lists every status, in workflow order, to users who can change status. Read-only users see only the statuses their applications are in, not the interview, offer and joining stages they take no part in.
- Shortlisters keep **Mark Eligibility** and **Download Documents**.

## Eligibility and shortlisting (who changes what)
- **Eligibility is set by hand, not from scores.** Mark Eligibility (here, in bulk, or on the application) may be used by the recruitment team (full access) or the job's Shortlisting Committee members (`pathways.api.scoring.can_shortlist`). Eligible moves a Submitted application to Under Review; Not eligible needs a reason and moves it to Not Selected (regret email if that rule is on).
- **Scores never change the status.** Each member saves their own score (`save_my_shortlisting_score`); the panel decision (Shortlist / Reject, recorded by any committee member or the recruitment team) moves the application to Shortlisted or Not Selected and carries the members' average.
- There is no automatic threshold at shortlisting. A rubric's `pass_threshold_percent` is used only on interview panels.

## Why not linked fields in get_list
Committee members (Shortlisting / Selection Committee Member, Tagged Colleague) have no Read on Candidate or Job Opening. Frappe v16 silently drops `candidate.full_name`-style columns for DocTypes the user cannot read, so the page showed candidate and job IDs and empty Email / Mobile / Department. The Application detail page already shows these users every Candidate field, so the list shows nothing new.

## Tests
- `pathways.tests.test_application_list`
- Browser: `pathways/tests/shortlisting_e2e/ui/applications_list_access.spec.js` (shortlister vs recruiter; run as described in `shortlisting_scores.spec.js`)
