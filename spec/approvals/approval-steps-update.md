# Approval steps: update a sheet from its approval chain

## Problem
A Green Sheet (Pre-Recruitment or Post-Interview) or Appointment Order copies the approval chain's steps when it is submitted. Later changes to **Master Setup → Approval Chains** never reach documents already under approval. Example: a Vice Chancellor step was added to the Admin chain after `PWY-PREGS-2026-00008` was submitted, so that sheet still ended at the Registrar.

## Behaviour
- While a document is **Under Approval**, Pathways compares the steps still to come (current step onwards) with the chain that applies to the job **today**. The job's employment-type chain wins over the track-wide one.
- If they differ, the Green Sheet card shows a notice listing the chain's steps still to come, for example *Registrar → Vice Chancellor*.
- **Update Steps from Approval Chain** (shown to users with *write* on Approval Chain Template; by default System Manager and Pathways Admin) does three things:
  - keeps every step before the current one and every approval already given;
  - replaces the steps still to come with the chain's;
  - adds a comment on the document (before → after) and notifies the current step's approvers.
- Others see "Ask a Pathways administrator to update this sheet's steps."
- Nothing changes on its own. Draft, returned, approved or cancelled documents are not touched. **Withdraw** or **Revise & Resubmit** still takes the current chain, as before.

## Server
- `pathways.utils.approval`: `current_template`, `pending_template_steps`, `can_update_steps` (Role Permissions on Approval Chain Template) and `update_pending_steps`.
- `get_chain_status()` now returns `template_update: {steps, can_apply}`, or `null`.
- `POST pathways.api.approval.update_approval_steps(doctype, docname)` checks *read* on the document and *write* on Approval Chain Template. It refuses when nothing differs.

## Tests
- `pathways/tests/test_approval_steps_update.py` covers three cases:
  - a VC step added after submit reaches the sheet, and the Registrar's approval no longer ends the chain;
  - nothing is offered when the chain is unchanged;
  - a Recruiter is refused.
- Playwright: `tests/shortlisting_e2e/ui/portal_login_chain.spec.js`, the administrator update test.
