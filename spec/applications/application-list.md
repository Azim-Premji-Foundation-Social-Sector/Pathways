# Applications list

**Where:** Applications page (`/pathways/applications`), via `pathways.api.application.list_applications`.
**Who:** any staff (System) user. Candidates and Guests are refused.

## Behaviour
- Lists every application the user may read, newest first (up to 1000 rows). The page searches, filters and paginates in the browser.
- Rows come from `frappe.get_list("Application")`, so Role Permissions and the Application permission query apply. Committee members and tagged colleagues see only their own job openings' applications.
- Columns from linked records are added on the server for those rows only: candidate **name, email, mobile** (Candidate) and job **title, department** (Job Opening).

## Status by role
- **Shortlisters see no application status.** For a job where the user sits on the Shortlisting Committee, without full access to Application and without also being on that job's Selection Committee or tagged on it (`pathways.permissions.status_hidden_jobs`), the server leaves out `status`, `selection_outcome`, `selection_decided_on`, `regret_sent_on` and `interview_regret_sent_on`:
  - Applications list and Documents list: those values come back empty; the page drops the Status column and filter when no row has a status.
  - Application page: no status badge, no Activity timeline, no At a Glance card (interviews, offer, documents), no status on Other Applications.
  - Review panel, Mark Eligibility and the panel decision: no status in the reply or the toasts.
  - Shortlisting sheets (preview, .xlsx, Overall sheet) and Applications > Export: the Status columns stay, empty.
  - They keep eligibility, scores and the committee's own Shortlist / Reject decision.
- **Change Status** (bulk action) shows only to users with Write on Application (Role Permissions, `session.can('Application', 'write')`). The server still checks each application in `bulk_set_application_status`.
- Other read-only users (Selection Committee, Tagged Colleague) see the status; their Statuses filter lists only the statuses their applications are in.
- Not covered: Desk (`/app/application`) and `/api/resource/Application` still return the status field to a committee member with Desk access. Hiding it there needs a field permission level on `status`.

## Eligibility and shortlisting (who changes what)
- **Eligibility is set by hand, not from scores.** Mark Eligibility (here, in bulk, or on the application) may be used by the recruitment team (full access) or the job's Shortlisting Committee members (`pathways.api.scoring.can_shortlist`). Eligible moves a Submitted application to Under Review; Not eligible needs a reason and moves it to Not Selected (regret email if that rule is on).
- **Scores never change the status.** Each member saves their own score (`save_my_shortlisting_score`); the panel decision (Shortlist / Reject, recorded by any committee member or the recruitment team) moves the application to Shortlisted or Not Selected and carries the members' average.
- There is no automatic threshold at shortlisting. A rubric's `pass_threshold_percent` is used only on interview panels.

## Why not linked fields in get_list
Committee members (Shortlisting / Selection Committee Member, Tagged Colleague) have no Read on Candidate or Job Opening. Frappe v16 silently drops `candidate.full_name`-style columns for DocTypes the user cannot read, so the page showed candidate and job IDs and empty Email / Mobile / Department. The Application detail page already shows these users every Candidate field, so the list shows nothing new.

## Tests
- `pathways.tests.test_application_list`
- `pathways.tests.test_shortlister_status_hidden`
- Browser: `pathways/tests/shortlisting_e2e/ui/applications_list_access.spec.js` (shortlister vs recruiter; run as described in `shortlisting_scores.spec.js`)
