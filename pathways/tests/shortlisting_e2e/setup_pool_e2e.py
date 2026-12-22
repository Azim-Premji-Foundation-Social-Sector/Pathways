# Copyright (c) 2026, NLSIU and contributors
# For license information, please see license.txt

"""Data for ui/committee_pool.spec.js, on top of setup_e2e: the job's
committee is Asha + Bala (set up before the pool existed); the pool holds
Asha and Dave (Subject expert) for shortlisting; Carol is staff but not in
the pool; the job has an uploaded JD. cleanup() removes it all.
Developer-mode sites only."""

import json

import frappe

from pathways.tests.shortlisting_e2e import setup_e2e

POOL = "Committee Pool Member"
EXTRA = {"carol": "e2e-pool-carol@example.com", "dave": "e2e-pool-dave@example.com"}
JD_TEXT = b"E2E JD: eligibility criteria for the post"


def _wipe():
	frappe.db.delete(POOL)
	for f in frappe.get_all("File", filters={"file_name": "e2e-pool-jd.txt"}, pluck="name"):
		frappe.delete_doc("File", f, ignore_permissions=True, force=True)
	for email in EXTRA.values():
		if frappe.db.exists("User", email):
			frappe.delete_doc("User", email, ignore_permissions=True, force=True)


def run():
	data = setup_e2e.seed()
	frappe.set_user("Administrator")  # seed() leaves the last session's user set
	_wipe()
	for key, email in EXTRA.items():
		frappe.get_doc(
			{"doctype": "User", "email": email, "first_name": f"E2E {key.title()}", "user_type": "System User", "send_welcome_email": 0}
		).insert(ignore_permissions=True)
		frappe.get_doc("User", email).add_roles(setup_e2e.ROLE)  # a desk role: staff user

	asha = setup_e2e.MEMBERS["asha"]
	frappe.get_doc({"doctype": POOL, "member": asha, "can_shortlist": 1, "can_interview": 0}).insert(ignore_permissions=True)
	frappe.get_doc(
		{"doctype": POOL, "member": EXTRA["dave"], "can_shortlist": 1, "can_interview": 0, "designation_label": "Subject expert"}
	).insert(ignore_permissions=True)

	jd = frappe.get_doc(
		{
			"doctype": "File", "file_name": "e2e-pool-jd.txt", "is_private": 1, "content": JD_TEXT,
			"attached_to_doctype": "Job Opening", "attached_to_name": data["job"],
		}
	).insert(ignore_permissions=True)
	frappe.db.set_value("Job Opening", data["job"], "jd_attachment", jd.file_url)
	data["jd_text"] = JD_TEXT.decode()
	print(json.dumps(data))


def cleanup():
	setup_e2e._guard()
	_wipe()
	setup_e2e.cleanup()
