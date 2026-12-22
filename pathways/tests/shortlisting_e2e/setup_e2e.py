# Copyright (c) 2026, NLSIU and contributors
# For license information, please see license.txt

"""Data for the shortlisting-scores browser test (ui/shortlisting_scores.spec.js).

run(): two committee members, a recruiter, a closed Admin job with its committee and two
eligible candidates, no scores yet, and a signed-in session per member.
Re-running starts the job over. cleanup() removes it all. Developer-mode
sites only."""

import json

import frappe
from frappe import _

ROLE = "Pathways Shortlisting Committee Member"
MEMBERS = {"asha": "e2e-ss-asha@example.com", "bala": "e2e-ss-bala@example.com"}
JOB_TITLE = "E2E Shortlisting Scores Post"
CANDIDATES = ("E2E Candidate Asha Rao", "E2E Candidate Vikram Das")
# Full-access staff user for ui/applications_list_access.spec.js.
RECRUITER = ("e2e-ss-recruiter@example.com", "Pathways Recruiter")


def _guard():
	if not frappe.conf.developer_mode:
		frappe.throw(_("setup_e2e only runs on a developer-mode site."))


def _wipe():
	for job in frappe.get_all("Job Opening", filters={"job_title": JOB_TITLE}, pluck="name"):
		apps = frappe.get_all("Application", filters={"job_opening": job}, fields=["name", "candidate"])
		names = [a.name for a in apps] or [""]
		for doctype in ("Shortlisting Member Score", "Shortlisting Score"):
			for n in frappe.get_all(doctype, filters={"application": ["in", names]}, pluck="name"):
				frappe.delete_doc(doctype, n, ignore_permissions=True, force=True)
		for a in apps:
			frappe.db.delete("Application Status History", {"application": a.name})
			frappe.delete_doc("Application", a.name, ignore_permissions=True, force=True)
			frappe.delete_doc("Candidate", a.candidate, ignore_permissions=True, force=True)
		for c in frappe.get_all("Shortlisting Committee", filters={"job_opening": job}, pluck="name"):
			frappe.delete_doc("Shortlisting Committee", c, ignore_permissions=True, force=True)
		frappe.delete_doc("Job Opening", job, ignore_permissions=True, force=True)


def _session(user):
	from frappe.sessions import Session
	from werkzeug.test import EnvironBuilder
	from werkzeug.wrappers import Request

	frappe.local.request = Request(EnvironBuilder(path="/", headers={"User-Agent": "pathways-e2e"}).get_environ())
	frappe.local.request_ip = "127.0.0.1"
	frappe.local.form_dict = frappe._dict()
	sid = Session(user, full_name=user, user_type="System User").sid
	frappe.local.request = None
	return sid


def run():
	# bench execute commits when this returns, before the browser signs in.
	print(json.dumps(seed()))


def seed():
	"""The data run() prints, for other seeds to build on."""
	_guard()
	_wipe()
	for key, email in MEMBERS.items():
		if not frappe.db.exists("User", email):
			frappe.get_doc(
				{"doctype": "User", "email": email, "first_name": f"E2E {key.title()}", "user_type": "System User", "send_welcome_email": 0}
			).insert(ignore_permissions=True)
		user = frappe.get_doc("User", email)
		if ROLE not in frappe.get_roles(email):
			user.add_roles(ROLE)

	email, role = RECRUITER
	if not frappe.db.exists("User", email):
		frappe.get_doc(
			{"doctype": "User", "email": email, "first_name": "E2E Recruiter", "user_type": "System User", "send_welcome_email": 0}
		).insert(ignore_permissions=True)
	if role not in frappe.get_roles(email):
		frappe.get_doc("User", email).add_roles(role)

	job = frappe.get_doc(
		{
			"doctype": "Job Opening", "job_title": JOB_TITLE, "track": "Admin", "employment_type": "Permanent", "vacancies": 1,
			"department": frappe.db.get_value("Pathways Department", {}, "name"),
		}
	)
	job.flags.ignore_mandatory = True
	job.flags.ignore_validate = True
	job.insert(ignore_permissions=True)
	frappe.db.set_value("Job Opening", job.name, "status", "Closed")
	committee = frappe.get_doc(
		{"doctype": "Shortlisting Committee", "job_opening": job.name, "members": [{"member": m} for m in MEMBERS.values()]}
	)
	committee.flags.ignore_validate = True
	committee.insert(ignore_permissions=True)

	apps = []
	for i, name in enumerate(CANDIDATES, 1):
		candidate = frappe.get_doc(
			{"doctype": "Candidate", "full_name": name, "email": f"e2e-ss-candidate{i}@example.com", "mobile_number": f"900000000{i}"}
		)
		candidate.flags.ignore_validate = True
		candidate.insert(ignore_permissions=True)
		app = frappe.get_doc({"doctype": "Application", "candidate": candidate.name, "job_opening": job.name})
		app.flags.ignore_validate = True
		app.flags.ignore_mandatory = True
		app.insert(ignore_permissions=True)
		frappe.db.set_value("Application", app.name, {"status": "Under Review", "eligibility_status": "Eligible"})
		apps.append(app.name)

	sids = {key: _session(email) for key, email in MEMBERS.items()}
	sids["recruiter"] = _session(RECRUITER[0])
	return {"job": job.name, "applications": apps, "sids": sids}


def cleanup():
	_guard()
	_wipe()
	for email in (*MEMBERS.values(), RECRUITER[0]):
		frappe.db.delete("Sessions", {"user": email})
		if frappe.db.exists("User", email):
			frappe.delete_doc("User", email, ignore_permissions=True, force=True)
