# Committee & Interviewer Pool

**Where:** Master Setup > Interview & Selection > **Committee & Interviewer Pool** (DocType `Committee Pool Member`).
**Who manages it:** Pathways Admin and System Manager (full); Pathways Recruiter (read, add, edit). Change it on Roles & Permissions.

## What it is
A master list of the people who can be picked for committees, so each job's committee is chosen from it. Each entry holds:
- **Person**: a staff (System) user, once only. Administrator and disabled users are refused.
- **Default Role on Committee** and **External Expert**: filled in when the person is added to a committee; still changeable per job.
- **Can Shortlist**: offered for Shortlisting Committees.
- **Can Interview**: offered for Selection Committees (final interview panel) and Round 1 HR assessors.
- **Is Active**: untick to stop offering someone without deleting them.

## How the pickers use it
- **Pool not in use yet** (no active entry for that purpose): every staff user can be picked, exactly as before.
- **Pool in use**: the Shortlisting Committee dialog offers only Can Shortlist people. The Selection Committee dialog and the HR assessor picker offer only Can Interview people. The placeholder says "Search the committee pool" / "Search the interviewer pool".
- The two purposes are separate: a pool with only shortlisters leaves interview panels open to everyone.
- **People already on a committee (or already an HR assessor) always stay** when it is edited, shown by name, even if they are not in the pool.

## Server rules
- `pathways.utils.committee_pool`. The Shortlisting Committee, Selection Committee and Interview (HR assessors) controllers refuse a **new** member who is outside the pool while the pool is in use. This applies to Desk and the API too. Existing members are compared with the saved record and kept.
- Not checked during install, migrate, patches and data import.
- `get_committee_options` (adds `pool_active`) and `get_panel_options` still list every staff user, each flagged `in_pool` with the pool role, so the dialogs can show current members' names.

## Upgrade
- New DocType only; `bench migrate` creates it. Nothing changes until someone is added to the pool.

## Tests
- `pathways.tests.test_committee_pool` (`TestCommitteePool`)
- Browser: `pathways/tests/shortlisting_e2e/ui/committee_pool.spec.js`
