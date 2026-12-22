# Copyright (c) 2026, NLSIU and contributors
# For license information, please see license.txt

"""Shortlisters judge merit, not where a candidate stands: no API they
use returns an application's status (pathways.permissions.status_hidden_jobs).
Staff with full access, and members who also sit on the job's selection
committee, still get it."""

import frappe
from frappe.tests import IntegrationTestCase

from pathways.api.application import get_application_detail, get_application_status, list_applications
from pathways.api.scoring import get_application_for_review
from pathways.api.shortlisting_report import build_report
from pathways.utils.application_export import _Context, _record

SHORTLISTING_ROLE = "Pathways Shortlisting Committee Member"
SELECTION_ROLE = "Pathways Selection Committee Member"


def _user(label, roles):
	email = f"status-hidden-{label}-{frappe.generate_hash(length=6)}@example.com"
	frappe.get_doc(
		{"doctype": "User", "email": email, "first_name": label, "user_type": "System User", "send_welcome_email": 0}
	).insert(ignore_permissions=True)
	frappe.get_doc("User", email).add_roles(*roles)
	return email


def _committee(doctype, job, member):
	committee = frappe.get_doc({"doctype": doctype, "job_opening": job, "members": [{"member": member}]})
	committee.flags.ignore_validate = True
	committee.insert(ignore_permissions=True)


class TestShortlisterStatusHidden(IntegrationTestCase):
	def setUp(self):
		frappe.set_user("Administrator")
		job = frappe.get_doc(
			{
				"doctype": "Job Opening", "job_title": "Status Hidden Post", "track": "Admin", "employment_type": "Permanent",
				"vacancies": 1, "department": frappe.db.get_value("Pathways Department", {}, "name"),
			}
		)
		job.flags.ignore_mandatory = True
		job.flags.ignore_validate = True
		job.insert(ignore_permissions=True)
		self.job = job.name

		candidate = frappe.get_doc(
			{"doctype": "Candidate", "full_name": "Status Hidden Candidate", "email": f"status-hidden-{frappe.generate_hash(length=6)}@example.com", "mobile_number": "9000000001"}
		)
		candidate.flags.ignore_validate = True
		candidate.insert(ignore_permissions=True)
		app = frappe.get_doc({"doctype": "Application", "candidate": candidate.name, "job_opening": self.job})
		app.flags.ignore_validate = True
		app.flags.ignore_mandatory = True
		app.insert(ignore_permissions=True)
		frappe.db.set_value("Application", app.name, {"status": "Interview Scheduled", "eligibility_status": "Eligible"})
		self.app = app.name

		self.shortlister = _user("shortlister", (SHORTLISTING_ROLE,))
		_committee("Shortlisting Committee", self.job, self.shortlister)

	def tearDown(self):
		frappe.set_user("Administrator")

	def _as(self, user, fn, *args):
		frappe.set_user(user)
		try:
			return fn(*args)
		finally:
			frappe.set_user("Administrator")

	def _list_row(self, user):
		return next(r for r in self._as(user, list_applications) if r.name == self.app)

	def _export_status(self, user):
		def run():
			return _record(frappe.get_doc("Application", self.app), _Context())["values"]["status"]

		return self._as(user, run)

	def test_shortlister_gets_no_status(self):
		row = self._list_row(self.shortlister)
		self.assertIsNone(row.status)
		self.assertEqual(row.eligibility_status, "Eligible")

		detail = self._as(self.shortlister, get_application_detail, self.app)
		self.assertNotIn("status", detail)
		self.assertNotIn("selection_outcome", detail)
		self.assertEqual(detail["activity"], [])
		self.assertTrue(detail["status_hidden"])
		self.assertNotIn("status", {f["fieldname"] for tab in detail["layout"] for s in tab["sections"] for col in s["columns"] for f in col})

		card = self._as(self.shortlister, get_application_status, self.app)
		for key in ("status", "interviews", "offer_status", "document_status"):
			self.assertNotIn(key, card)

		review = self._as(self.shortlister, get_application_for_review, self.app)
		self.assertNotIn("status", review)
		self.assertTrue(review["status_hidden"])

		scoring = self._as(self.shortlister, build_report, self.job)["scoring"]
		self.assertIsNone(next(r for r in scoring["rows"] if r["application"] == self.app)["status"])
		self.assertIsNone(self._export_status(self.shortlister))

	def test_staff_and_selection_members_still_see_status(self):
		self.assertEqual(self._list_row("Administrator").status, "Interview Scheduled")
		self.assertEqual(get_application_detail(self.app)["status"], "Interview Scheduled")
		self.assertEqual(self._export_status("Administrator"), "Interview Scheduled")

		# On the job's selection committee as well: they follow the candidate on.
		frappe.get_doc("User", self.shortlister).add_roles(SELECTION_ROLE)
		_committee("Selection Committee", self.job, self.shortlister)
		self.assertEqual(self._list_row(self.shortlister).status, "Interview Scheduled")
		self.assertEqual(self._as(self.shortlister, get_application_status, self.app)["status"], "Interview Scheduled")


class TestCommitteeJobView(TestShortlisterStatusHidden):
	"""A shortlisting committee member's job page: the job description and a
	link to the applications, nothing a recruiter sets up or sends."""

	def test_shortlister_gets_committee_view(self):
		from pathways.api.job_opening import get_job_opening, get_job_opening_permissions

		detail = self._as(self.shortlister, get_job_opening, self.job)
		self.assertTrue(detail["committee_view"])
		self.assertNotIn("application_counts", detail)
		self.assertNotIn("shortlisting", detail)
		self.assertEqual(detail["job_title"], "Status Hidden Post")
		perms = self._as(self.shortlister, get_job_opening_permissions, self.job)
		self.assertTrue(perms["committee_view"])
		self.assertFalse(perms["can_write"])

		staff = get_job_opening(self.job)
		self.assertFalse(staff["committee_view"])
		self.assertIn("application_counts", staff)
		self.assertIn("shortlisting", staff)

	def test_shortlister_cannot_send_regrets(self):
		from pathways.api.scoring import send_regret_emails

		with self.assertRaises(frappe.PermissionError):
			self._as(self.shortlister, send_regret_emails, self.job)
