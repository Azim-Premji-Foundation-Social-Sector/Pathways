# Shortlisting: scores by member, average and panel decision

**Where:** application page › Shortlisting Score card; job page › Shortlisting sheet › **View** (Scores / Full sheet) and **Excel**.
**Who:** members of the job's Shortlisting Committee score on the application page. Staff with full access to applications also use the job page's sheet. Since 2026-12-22, committee-only members see only the JD and the applications on the job page (spec/access/committee-job-access.md).

## Behaviour
- **Each member scores separately.** On the application page a member enters their own rubric scores and clicks **Save my score**. This saves their scores only: no decision, no status change. Saving again updates their score; there is one score per member per candidate.
- **The panel decides on the average.** Any committee member records **Shortlist / Reject** with remarks (the panel decision). If they filled in their own scores, those are saved with the decision. If they left them blank, the decision is taken on the existing average, which needs at least one member's score when the rubric has criteria. The application status changes as before (Shortlisted / Not Selected). Shortlisters are not shown the status (see [Applications list](../applications/application-list.md#status-by-role)).
- **The card** shows the panel decision (or "No panel decision yet"), the average per criterion and in total with bars, "n of m members scored", each member's total (you are marked), and who has not scored yet. It opens on the inputs only while nobody has scored or decided.
- **The decision follows later scores.** When a member saves or changes a score after the decision, the decision's criteria and total update to the new average. The decision itself does not change.
- **Shortlisting sheet › Scores** (default view):
  - Top: applications, eligible, scored by every member, shortlisted against the 1:N target, and each member's progress (x of eligible).
  - Search, a filter (Eligible / Needs scores / Undecided / Shortlisted / Not shortlisted) and sort (average high→low by default).
  - One row per candidate: average per criterion and total with bars, scored count, and the decision.
  - A row opens to each member's scores and note, the average row and the panel's remarks, with a link to the application.
- **Full sheet** is the workflow folder's sheet, column for column. Its score columns show the **average**, also before a decision. A **Member Scores** sheet lists each member's scores plus an AVERAGE row per candidate. The Excel download has the same sheets. "Assessed by" lists the members who scored.

## Data
- `Shortlisting Member Score` (one per application and member): application, shortlisting_committee, member, rubric, total_score, recorded_as_panel, remarks (member's note), criteria (Score Criterion Value).
- `Shortlisting Score` stays the panel decision (is_shortlisted, remarks). Its criteria and total are the members' average (`pathways.utils.member_scores`), so every existing report reads the average.
- Scores of any member lock the job's rubric (`rubric_in_use`), and count as rubric usage (`rubric_usage`), as decisions do.

## Permissions
- Committee members read every member's scores for their own committees' jobs, and write only their own (`has_shortlisting_member_score_permission`, `get_shortlisting_member_score_permission_query_conditions`). Pathways Admin / System Manager have full access; Recruiter reads.
- `save_my_shortlisting_score` (POST) always saves the session user's own score, after the job's committee / full-access check (`can_shortlist`). Scores must cover every criterion, each within the rubric's best score; the candidate must be eligible.

## API
- `pathways.api.scoring.save_my_shortlisting_score(application, criteria)`: a member's own scores.
- `pathways.api.scoring.submit_shortlisting_score(...)`: the panel decision; `criteria`, if sent, are the caller's own scores.
- `get_application_for_review` adds `member_scores`, `my_score`, `average` and `committee_members`.
- `get_shortlisting_report` adds `scoring` (criteria, committee, target, and per candidate: members, average, decision).

## Upgrade
- Patch `pathways.patches.v1_0.panel_scores_to_member_scores`: every earlier Shortlisting Score with rubric scores becomes one member score, marked **recorded as the panel's common score** and in the name of whoever last saved it, so averages equal the old scores. It skips (and logs) bad old rows, and is safe to run twice.
- The committee email still says the panel "should arrive at a common score". Reword it in Email Setup if members now score separately.

## Tests
- `pathways.tests.test_member_scores` (backend), `pathways.tests.test_position_rubric`
- Browser: `pathways/tests/shortlisting_e2e/ui/shortlisting_scores.spec.js` (seeds and removes its own data via `setup_e2e`; developer-mode site). Run with `cd apps/pathways/pathways/tests/shortlisting_e2e/ui && npx playwright test`.
