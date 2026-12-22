# Copyright (c) 2026, NLSIU and contributors
# For license information, please see license.txt

"""Data for ui/portal_login_chain.spec.js:
- a candidate portal login (Website User + Candidate role) with a password
  made up for this run, for the portal's own login page;
- a Pre-Recruitment Green Sheet submitted on a Recruiter > Registrar chain,
  to which a Vice Chancellor step was added afterwards, and a Pathways Admin
  session to update it.
cleanup() removes it all. Developer-mode sites only."""

import json

import frappe
from frappe.utils.password import update_password

from pathways.permissions import CANDIDATE_ROLE
from pathways.tests.shortlisting_e2e.setup_e2e import _guard, _session

CANDIDATE = "e2e-portal-candidate@example.com"
ADMIN = "e2e-chain-admin@example.com"
TRACK = "E2E Chain Track"
TEMPLATE = "E2E Chain Pre-Recruitment"
JOB_TITLE = "E2E Chain Update Analyst"
SHEET = "Pre-Recruitment Green Sheet"


def _step(sequence, role, label):
	return {"sequence": sequence, "approver_type": "Role", "approver_role": role, "approver_label": label}


def _wipe():
	for job in frappe.get_all("Job Opening", filters={"job_title": JOB_TITLE}, pluck="name"):
		for sheet in frappe.get_all(SHEET, filters={"job_opening": job}, fields=["name", "docstatus"], order_by="creation desc"):
			if sheet.docstatus == 1:
				frappe.get_doc(SHEET, sheet.name).cancel()
			frappe.delete_doc(SHEET, sheet.name, ignore_permissions=True, force=True)
		frappe.delete_doc("Job Opening", job, ignore_permissions=True, force=True)
	if frappe.db.exists("Approval Chain Template", TEMPLATE):
		frappe.delete_doc("Approval Chain Template", TEMPLATE, ignore_permissions=True, force=True)
	if frappe.db.exists("Recruitment Track", TRACK):
		frappe.delete_doc("Recruitment Track", TRACK, ignore_permissions=True, force=True)
	for email in (CANDIDATE, ADMIN):
		frappe.db.delete("Sessions", {"user": email})
		if frappe.db.exists("User", email):
			frappe.delete_doc("User", email, ignore_permissions=True, force=True)


def run():
	_guard()
	frappe.set_user("Administrator")
	_wipe()

	frappe.get_doc(
		{"doctype": "User", "email": CANDIDATE, "first_name": "E2E Portal", "user_type": "Website User", "send_welcome_email": 0, "roles": [{"role": CANDIDATE_ROLE}]}
	).insert(ignore_permissions=True)
	password = f"E2e#{frappe.generate_hash(length=10)}"
	update_password(CANDIDATE, password)

	frappe.get_doc(
		{"doctype": "User", "email": ADMIN, "first_name": "E2E Chain Admin", "user_type": "System User", "send_welcome_email": 0, "roles": [{"role": "Pathways Admin"}]}
	).insert(ignore_permissions=True)

	frappe.get_doc({"doctype": "Recruitment Track", "track_name": TRACK, "is_active": 1}).insert(ignore_permissions=True)
	template = frappe.get_doc(
		{
			"doctype": "Approval Chain Template",
			"template_name": TEMPLATE,
			"track": TRACK,
			"applies_to": SHEET,
			"is_active": 1,
			"steps": [_step(1, "Pathways Recruiter", "Recruiter"), _step(2, "Pathways Registrar", "Registrar")],
		}
	).insert(ignore_permissions=True)
	job = frappe.get_doc(
		{
			"doctype": "Job Opening", "job_title": JOB_TITLE, "track": TRACK, "employment_type": "Permanent", "vacancies": 1,
			"status": "Draft", "department": frappe.db.get_value("Pathways Department", {}, "name"),
		}
	).insert(ignore_permissions=True)
	sheet = frappe.get_doc({"doctype": SHEET, "job_opening": job.name, "justification_note": "E2E"}).insert(ignore_permissions=True)
	sheet.submit()
	# The chain gains a Vice Chancellor step after the sheet was submitted.
	template.append("steps", _step(3, "Pathways Vice Chancellor", "Vice Chancellor"))
	template.save(ignore_permissions=True)

	print(json.dumps({"candidate": CANDIDATE, "password": password, "job": job.name, "sheet": sheet.name, "sids": {"admin": _session(ADMIN)}}))


def cleanup():
	_guard()
	frappe.set_user("Administrator")
	_wipe()
