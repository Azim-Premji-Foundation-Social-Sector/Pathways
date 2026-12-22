# Copyright (c) 2026, NLSIU and contributors
# For license information, please see license.txt

"""A Green Sheet freezes its approval steps at submit, so a step added to the
Approval Chain later (e.g. the Vice Chancellor) never reached a sheet already
under approval. An administrator can now bring the steps still to come in
line with the chain, keeping every approval already given."""

import frappe
from frappe.tests import IntegrationTestCase

from pathways.api.approval import get_approval_chain_status, record_approval_action, update_approval_steps

DOCTYPE = "Pre-Recruitment Green Sheet"


def _user(role):
	return frappe.get_doc(
		{
			"doctype": "User",
			"email": f"chainupd-{frappe.scrub(role)}-{frappe.generate_hash(length=6)}@example.com",
			"first_name": role.replace("Pathways ", ""),
			"send_welcome_email": 0,
			"user_type": "System User",
			"roles": [{"role": role}],
		}
	).insert(ignore_permissions=True).name


def _step(sequence, role, label):
	return {"sequence": sequence, "approver_type": "Role", "approver_role": role, "approver_label": label}


class TestApprovalStepsUpdate(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		frappe.set_user("Administrator")
		cls.track = f"Chain Update Track {frappe.generate_hash(length=5)}"
		frappe.get_doc({"doctype": "Recruitment Track", "track_name": cls.track, "is_active": 1}).insert(ignore_permissions=True)
		cls.department = frappe.db.get_value("Pathways Department", {}, "name") or (
			frappe.get_doc({"doctype": "Pathways Department", "department_name": "Chain Update Dept"}).insert(ignore_permissions=True).name
		)
		cls.recruiter = _user("Pathways Recruiter")
		cls.registrar = _user("Pathways Registrar")
		cls.admin = _user("Pathways Admin")
		cls.template = frappe.get_doc(
			{
				"doctype": "Approval Chain Template",
				"template_name": f"Chain Update {frappe.generate_hash(length=6)}",
				"track": cls.track,
				"applies_to": DOCTYPE,
				"is_active": 1,
				"steps": [_step(1, "Pathways Recruiter", "Recruiter")],
			}
		).insert(ignore_permissions=True)

	def setUp(self):
		frappe.set_user("Administrator")
		# Tests share the class's records (rolled back per class): reset the chain.
		template = frappe.get_doc("Approval Chain Template", self.template.name)
		template.set("steps", [_step(1, "Pathways Recruiter", "Recruiter"), _step(2, "Pathways Registrar", "Registrar")])
		template.save(ignore_permissions=True)
		job = frappe.get_doc(
			{
				"doctype": "Job Opening",
				"job_title": "Chain Update Analyst",
				"track": self.track,
				"department": self.department,
				"employment_type": "Permanent",
				"vacancies": 1,
				"status": "Draft",
			}
		).insert(ignore_permissions=True)
		sheet = frappe.get_doc({"doctype": DOCTYPE, "job_opening": job.name, "justification_note": "Needed"}).insert(ignore_permissions=True)
		sheet.submit()
		self.sheet = sheet.name

	def tearDown(self):
		frappe.set_user("Administrator")

	def _add_vc_step(self):
		template = frappe.get_doc("Approval Chain Template", self.template.name)
		template.append("steps", _step(3, "Pathways Vice Chancellor", "Vice Chancellor"))
		template.save(ignore_permissions=True)

	def _approve(self, user):
		frappe.set_user(user)
		record_approval_action(DOCTYPE, self.sheet, "Approved", "ok")
		frappe.set_user("Administrator")

	def _labels(self):
		doc = frappe.get_doc(DOCTYPE, self.sheet)
		return [s.approver_label for s in sorted(doc.approval_steps, key=lambda s: s.sequence)]

	def test_vc_step_added_after_submit_reaches_sheet(self):
		"""The bug: VC was added to the chain after submit and the sheet ended at the Registrar."""
		self._approve(self.recruiter)
		self._add_vc_step()

		frappe.set_user(self.admin)
		status = get_approval_chain_status(DOCTYPE, self.sheet)
		self.assertEqual(status["template_update"]["steps"], ["Registrar", "Vice Chancellor"])
		self.assertTrue(status["template_update"]["can_apply"])

		update_approval_steps(DOCTYPE, self.sheet)
		frappe.set_user("Administrator")
		self.assertEqual(self._labels(), ["Recruiter", "Registrar", "Vice Chancellor"])
		doc = frappe.get_doc(DOCTYPE, self.sheet)
		self.assertEqual(doc.current_approval_level, 2)
		self.assertEqual([r.sequence for r in doc.approval_log if r.action == "Approved"], [1])
		self.assertIsNone(get_approval_chain_status(DOCTYPE, self.sheet)["template_update"])

		# The Registrar's approval no longer ends the chain: the VC is next.
		self._approve(self.registrar)
		doc = frappe.get_doc(DOCTYPE, self.sheet)
		self.assertEqual(doc.status, "Under Approval")
		self.assertEqual(doc.current_approval_level, 3)

	def test_nothing_offered_when_chain_unchanged(self):
		frappe.set_user(self.admin)
		self.assertIsNone(get_approval_chain_status(DOCTYPE, self.sheet)["template_update"])
		with self.assertRaises(frappe.ValidationError):
			update_approval_steps(DOCTYPE, self.sheet)

	def test_only_chain_editors_may_update(self):
		"""Role Permissions on Approval Chain Template decide: a Recruiter (read only) is refused."""
		self._add_vc_step()
		frappe.set_user(self.recruiter)
		status = get_approval_chain_status(DOCTYPE, self.sheet)
		self.assertFalse(status["template_update"]["can_apply"])
		with self.assertRaises(frappe.PermissionError):
			update_approval_steps(DOCTYPE, self.sheet)
		frappe.set_user("Administrator")
		self.assertEqual(self._labels(), ["Recruiter", "Registrar"])
