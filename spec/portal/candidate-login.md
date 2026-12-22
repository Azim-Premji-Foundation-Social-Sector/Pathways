# Candidate login page

## Problem
On a site shared with SLCM, the site's `/login` is SLCM's page, with three tabs: Staff, Faculty & Student, and Parent & Guardian. It refuses accounts with no SLCM record, so candidates saw "This account doesn't have access to SLCM".

## Behaviour
- `/pathways/portal/login` is the candidate login. It has one form: *Email, mobile number or Candidate ID* and *Password*.
  - It posts to Frappe's standard `/api/method/login`, without SLCM's tab field, so SLCM's staff/student rules do not apply.
  - After login, a candidate goes back to `?next=` (only `/portal/...` paths are followed). Staff go to `/pathways`.
  - If two-factor login is on, the page hands over to the site's `/login`.
- Staff keep using `/login`. The page has a small "staff login" link, and the Welcome page has a "Candidate login" link.
- **Forgot password?** calls `pathways.utils.candidate_account.send_candidate_password_reset(login)`:
  - it is guest, POST-only and rate-limited (5 per hour per IP);
  - it resolves an email, Candidate ID or mobile number;
  - it emails Frappe's reset link only to an enabled **Website User** with the Candidate role;
  - it gives the same answer whether or not an account matched.
  After the new password is set, the candidate lands on *My applications*: SLCM's `custom_update_password` honours Pathways' `redirect_after_login`.

## Links in emails and pages
| Where | Link |
|---|---|
| *Candidate Portal Login* email (new account) | Login page: `/pathways/portal/login` |
| *Candidate Portal Login (Existing Account)* email | Login page: `/pathways/portal/login`; Forgot password: `/pathways/portal/login?forgot=1` (opens the reset dialog) |
| Change password → Forgot your current password | Frappe reset email; returns to `/pathways/portal/applications` |
| Offer, interview RSVP, status and onboarding emails | `/pathways/portal/applications/...`: signed-out visitors go to the candidate login, then back to that page |
| Portal top bar, job board, apply form, Welcome page | `/pathways/portal/login?next=...` |
| Portal logout | `/pathways/portal/login` |
| **Old emails** with `/login?redirect-to=/pathways/portal/...` | `pathways.utils.candidate_login` (`before_request`) sends a signed-out GET to `/pathways/portal/login?next=...`. Plain `/login`, staff links (`/login?redirect-to=/pathways`) and signed-in users are untouched. |

Staff emails (welcome / set-password, committee JD link) keep `/login`.

## Staff accounts cannot be candidates
A login with any desk role (for example a committee role) is a System User. Pathways treats it as staff: it cannot apply, and the portal shows "You are signed in as staff". To test the applicant journey, use an email with no Pathways staff roles.

## Tests
- `pathways/tests/test_candidate_account.py`:
  - `TestCandidateLoginPage` covers reset by email, ID or mobile; staff and unknown logins; and the emailed links;
  - `TestOldCandidateLoginLinks` covers the old-link redirect and what it leaves alone.
- Playwright `tests/shortlisting_e2e/ui/portal_login_chain.spec.js` covers:
  - the redirect and no SLCM tabs;
  - an old emailed `/login` link;
  - a wrong password;
  - a real candidate login;
  - the reset link (`?forgot=1`).
