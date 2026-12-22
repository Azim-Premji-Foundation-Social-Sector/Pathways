# Copyright (c) 2026, NLSIU and contributors
# For license information, please see license.txt

"""Candidate portal logins (pathways.utils.candidate_account)."""

from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase

from pathways.permissions import CANDIDATE_ROLE
from pathways.utils.candidate_account import link_existing_account


def _user(email, user_type="Website User", roles=()):
	frappe.get_doc(
		{
			"doctype": "User",
			"email": email,
			"first_name": "Existing",
			"user_type": user_type,
			"send_welcome_email": 0,
			"roles": [{"role": r} for r in roles],
		}
	).insert(ignore_permissions=True)
	return email


def _candidate(email):
	return (
		frappe.get_doc({"doctype": "Candidate", "full_name": "Existing Login", "email": email, "mobile_number": "9876501234"})
		.insert(ignore_permissions=True)
		.name
	)


class TestCandidateAccount(IntegrationTestCase):
	def test_guest_application_with_existing_login(self):
		"""Someone applies as a guest with an email that already has a login on the site
		(e.g. an SLCM account): that login gets the Candidate role and owns the record, and
		is told once to sign in with the existing password. The password is never sent."""
		email = _user(f"existing-{frappe.generate_hash(length=6)}@example.com")
		candidate = _candidate(email)
		with patch("pathways.utils.communication._send_event") as send:
			self.assertTrue(link_existing_account(candidate))
			self.assertIn(CANDIDATE_ROLE, frappe.get_roles(email))
			self.assertEqual(frappe.db.get_value("Candidate", candidate, "owner"), email)
			kwargs = send.call_args.kwargs
			self.assertEqual(kwargs["rule_event"], "candidate_portal_existing_account")
			self.assertEqual(kwargs["candidate"]["email"], email)
			self.assertNotIn("temporary_password", kwargs["context"])
			# A second application: already a candidate, no second email.
			self.assertFalse(link_existing_account(candidate))
			self.assertEqual(send.call_count, 1)

	def test_staff_login_is_left_alone(self):
		"""A staff (System User) login never becomes a candidate login this way."""
		email = _user(f"staff-{frappe.generate_hash(length=6)}@example.com", "System User", roles=("Pathways Recruiter",))
		candidate = _candidate(email)
		with patch("pathways.utils.communication._send_event") as send:
			self.assertFalse(link_existing_account(candidate))
		send.assert_not_called()
		self.assertNotIn(CANDIDATE_ROLE, frappe.get_roles(email))

	def test_existing_rule_and_template(self):
		"""The email is set up in Email Setup like every other recruitment email."""
		template = frappe.db.get_value("Recruitment Email Rule", "candidate_portal_existing_account", "email_template")
		self.assertEqual(template, "Candidate Portal Login (Existing Account)")
		self.assertNotIn("temporary_password", frappe.db.get_value("Email Template", template, "response"))

	def test_candidate_password_reset_email(self):
		"""Regression: Frappe 16.61 renamed User.reset_password(), which broke
		'Forgot your current password' on the candidate portal."""
		from pathways.utils.candidate_account import send_my_password_reset

		email = _user(f"reset-{frappe.generate_hash(length=6)}@example.com", roles=(CANDIDATE_ROLE,))
		frappe.set_user(email)
		try:
			with patch("frappe.core.doctype.user.user.User.password_reset_mail") as mail:
				result = send_my_password_reset()
		finally:
			frappe.set_user("Administrator")
		self.assertTrue(result["email"].endswith("@example.com"))
		self.assertIn("/update-password?key=", mail.call_args.args[0])
		self.assertTrue(frappe.db.get_value("User", email, "reset_password_key"))


class TestCandidateLoginPage(IntegrationTestCase):
	"""The portal's own login page (/pathways/portal/login): candidates never
	go to the site's /login, which on a shared site is SLCM's and refuses them."""

	def _reset(self, login):
		from pathways.utils.candidate_account import send_candidate_password_reset

		frappe.set_user("Guest")
		try:
			with patch("frappe.core.doctype.user.user.User.password_reset_mail") as mail:
				result = send_candidate_password_reset(login)
		finally:
			frappe.set_user("Administrator")
		return result, mail

	def test_reset_by_email_candidate_id_or_mobile(self):
		email = _user(f"login-{frappe.generate_hash(length=6)}@example.com", roles=(CANDIDATE_ROLE,))
		username = f"PWYC{frappe.generate_hash(length=6)}"
		frappe.db.set_value("User", email, {"username": username, "mobile_no": "9876512345"})
		for login in (email, username, "+91 98765-12345"):
			frappe.db.set_value("User", email, "reset_password_key", "")
			result, mail = self._reset(login)
			self.assertIn("If a candidate account matches", result["message"])
			mail.assert_called_once()
			self.assertTrue(frappe.db.get_value("User", email, "reset_password_key"), login)

	def test_reset_never_touches_staff_or_reveals_accounts(self):
		"""Staff (System User) logins and unknown logins get the same answer and no email."""
		staff = _user(f"login-staff-{frappe.generate_hash(length=6)}@example.com", "System User", roles=("Pathways Recruiter",))
		frappe.db.set_value("User", staff, "reset_password_key", "")
		known, mail = self._reset(staff)
		mail.assert_not_called()
		self.assertFalse(frappe.db.get_value("User", staff, "reset_password_key"))
		unknown, mail = self._reset("nobody-here@example.com")
		mail.assert_not_called()
		self.assertEqual(known, unknown)

	def test_login_emails_link_to_portal_login(self):
		"""The emailed login and reset links open the candidate login page, not /login."""
		email = _user(f"login-link-{frappe.generate_hash(length=6)}@example.com")
		candidate = _candidate(email)
		with patch("pathways.utils.communication._send_event") as send:
			link_existing_account(candidate)
		context = send.call_args.kwargs["context"]
		self.assertTrue(context["login_link"].endswith("/pathways/portal/login"))
		self.assertTrue(context["reset_link"].endswith("/pathways/portal/login?forgot=1"))


class TestOldCandidateLoginLinks(IntegrationTestCase):
	"""Login emails sent earlier link to /login?redirect-to=/pathways/portal/...:
	a signed-out visit there goes to the portal's login; nothing else changes."""

	def target(self, path="/login", method="GET", user="Guest", **args):
		from pathways.utils.candidate_login import candidate_login_target

		return candidate_login_target(path, method, user, args)

	def test_old_links_go_to_portal_login(self):
		self.assertEqual(
			self.target(**{"redirect-to": "/pathways/portal/applications"}),
			"/pathways/portal/login?next=%2Fportal%2Fapplications",
		)
		self.assertEqual(
			self.target(**{"redirect-to": "/pathways/portal/jobs/JOB-1/apply"}),
			"/pathways/portal/login?next=%2Fportal%2Fjobs%2FJOB-1%2Fapply",
		)
		self.assertEqual(self.target(**{"redirect-to": "/pathways/portal"}), "/pathways/portal/login?next=%2Fportal%2Fapplications")

	def test_everything_else_untouched(self):
		self.assertIsNone(self.target())
		self.assertIsNone(self.target(**{"redirect-to": "/pathways"}))
		self.assertIsNone(self.target(**{"redirect-to": "/student-portal"}))
		self.assertIsNone(self.target(**{"redirect-to": "/pathways/portal-evil"}))
		self.assertIsNone(self.target(**{"redirect-to": "/pathways/portal//evil.com"}))
		self.assertIsNone(self.target(user="someone@example.com", **{"redirect-to": "/pathways/portal/applications"}))
		self.assertIsNone(self.target(method="POST", **{"redirect-to": "/pathways/portal/applications"}))
		self.assertIsNone(self.target(path="/desk", **{"redirect-to": "/pathways/portal/applications"}))
