# Committee access to the job page and the ad

**Who:** Pathways Shortlisting Committee Member, Pathways Selection Committee Member.

## Behaviour
- Committee members can open the job page (`/pathways/jobs/<job>`) of the jobs whose committee they sit on. The shortlisting committee email links there, and so does the application page's **Open job** button. The page is read-only for them: no Edit or Advertise, and staff-only panels (interviews, green sheets, selection) stay hidden.
- Other jobs stay closed to them. The job list and search show only their committees' jobs.
- The **"available here"** link in the shortlisting committee email (`jd_view_link`) opens the job's **uploaded JD** directly, shown in the browser (`pathways.api.job_opening.open_job_description`):
  - Logged out: the login page first, then back to the JD. Guests get only that redirect, nothing else (rate-limited).
  - Signed in: needs read on the job (committee members have it for their own jobs). The file is served from the endpoint, so a JD attached to the green sheet opens too.
  - No JD uploaded: the job posting page opens (`posting_link`, `/pathways/portal/jobs/<job>`), as before. For staff who may read the job it opens even after the ad closed, shows "Applications closed", and Apply is disabled for staff.
- Guests and candidates still see a closed job as "not currently open". Applying and saving drafts (`_get_public_job`) still need the job to be Advertised, for everyone.

## How
- Job Opening DocType grants Read (and Print) to both committee roles. Scoping to their own jobs comes from `pathways.permissions.get_job_opening_permission_query_conditions` and `has_job_opening_permission`. Before this, Frappe refused the page at role level before those hooks ran, so it was blank.
- `pathways.api.application.get_job_opening_detail` uses `_get_staff_readable_job` (System User + `has_permission("read")` on that job) before falling back to the Advertised-only `_get_public_job`.

## Upgrade
- Patch `pathways.patches.v1_0.committee_reads_job_opening`: on sites whose Job Opening permissions were customised on Roles & Permissions, adds the Read rows. Other changes are kept, and it is safe to run twice.
- Patch `pathways.patches.v1_0.committee_email_jd_link`: in the stored "Shortlisting Committee Invitation" template, points only the "available here" link at `{{ jd_view_link }}` (whatever attributes the editor added); other edits are kept. Adds `jd_view_link` to the rule's variables. Safe to run twice.

## Tests
- `pathways.tests.test_committee_job_access`
- `pathways.tests.test_committee_pool` (`TestCommitteeEmailJDLink`)
- Browser: `pathways/tests/shortlisting_e2e/ui/committee_pool.spec.js`
