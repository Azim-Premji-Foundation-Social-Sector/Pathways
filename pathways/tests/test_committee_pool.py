# Copyright (c) 2026, NLSIU and contributors
# For license information, please see license.txt

"""Committee & Interviewer Pool, and the committee email's JD link.

Pool: an empty pool changes nothing; once it has entries for a purpose,
new shortlisting members / panellists / HR assessors must come from it,
while people already on a committee stay. The "ad is available here" link
opens the uploaded JD for the job's committee (login first for guests) and
falls back to the posting page when there is no JD."""

import frappe
from frappe.tests import IntegrationTestCase

from pathways.api.interviews import get_panel_options
from pathways.api.job_opening import open_job_description
from pathways.api.scoring import get_committee_options
from pathways.utils.communication import job_email_context, template_body

POOL = "Committee Pool Member"


def _user(label, role="Pathways Recruiter"):
	email = f"pool-{label}-{frappe.generate_hash(length=6)}@example.com"
	frappe.get_doc(
		{"doctype": "User", "email": email, "first_name": f"Pool {label}", "user_type": "System User", "send_welcome_email": 0}
	).insert(ignore_permissions=True)
	# A desk role keeps them staff (System) users, as committee members are.
	frappe.get_doc("User", email).add_roles(role)
	return email


def _job(title="Pool Test Post"):
	job = frappe.get_doc(
		{
			"doctype": "Job Opening", "job_title": title, "track": "Admin", "employment_type": "Permanent", "vacancies": 1,
			"department": frappe.db.get_value("Pathways Department", {}, "name"),
		}
	)
	job.flags.ignore_mandatory = True
	job.flags.ignore_validate = True
	job.insert(ignore_permissions=True)
	frappe.db.set_value("Job Opening", job.name, "status", "Closed")
	return job.name


def _pool(user, shortlist=1, interview=1, active=1, label=None, external=0):
	return frappe.get_doc(
		{
			"doctype": POOL, "member": user, "can_shortlist": shortlist, "can_interview": interview, "is_active": active,
			"designation_label": label, "is_external_expert": external,
		}
	).insert(ignore_permissions=True)


def _shortlisting(job, members):
	return frappe.get_doc(
		{"doctype": "Shortlisting Committee", "job_opening": job, "members": [{"member": m} for m in members]}
	).insert(ignore_permissions=True)


def _selection(job, members):
	return frappe.get_doc(
		{"doctype": "Selection Committee", "job_opening": job, "members": [{"member": m} for m in members]}
	).insert(ignore_permissions=True)


class TestCommitteePool(IntegrationTestCase):
	def setUp(self):
		frappe.set_user("Administrator")
		frappe.db.delete(POOL)  # rollback is per class: start each test with an empty pool
		settings = frappe.get_single("Pathways Settings")
		settings.db_set({"min_shortlisting_committee_size": 2, "max_shortlisting_committee_size": 3,
			"min_selection_committee_size": 3, "max_selection_committee_size": 5})
		frappe.clear_document_cache("Pathways Settings", "Pathways Settings")
		self.a, self.b, self.c, self.d = (_user(x) for x in "abcd")

	def tearDown(self):
		frappe.set_user("Administrator")

	def test_empty_pool_changes_nothing(self):
		_shortlisting(_job(), [self.a, self.b])
		_selection(_job(), [self.a, self.b, self.c])
		options = get_committee_options()
		self.assertFalse(options["pool_active"])
		self.assertTrue(all(not u["in_pool"] for u in options["users"]))

	def test_new_members_come_from_the_pool(self):
		_pool(self.a, interview=0, label="Chairperson")
		_pool(self.b, interview=0)
		self.assertRaisesRegex(frappe.ValidationError, "Not in the Committee", _shortlisting, _job(), [self.a, self.c])
		_shortlisting(_job(), [self.a, self.b])

		options = get_committee_options()
		self.assertTrue(options["pool_active"])
		by_name = {u["name"]: u for u in options["users"]}
		self.assertTrue(by_name[self.a]["in_pool"])
		self.assertEqual(by_name[self.a]["pool_designation_label"], "Chairperson")
		self.assertFalse(by_name[self.c]["in_pool"])  # still listed, for names of current members

	def test_existing_members_stay_when_the_committee_is_edited(self):
		committee = _shortlisting(_job(), [self.c, self.d])  # set up before the pool existed
		_pool(self.a, interview=0)
		_pool(self.b, interview=0)

		committee.reload()
		committee.append("members", {"member": self.a})
		committee.save(ignore_permissions=True)  # c and d stay, a is from the pool

		committee.reload()
		committee.members = [row for row in committee.members if row.member != self.a]
		committee.append("members", {"member": self.b})
		committee.save(ignore_permissions=True)

		committee.reload()
		committee.members = [row for row in committee.members if row.member != self.b]
		committee.append("members", {"member": _user("e")})
		self.assertRaises(frappe.ValidationError, committee.save, ignore_permissions=True)

	def test_purposes_are_separate(self):
		# A shortlisting-only pool leaves interview panels open to everyone.
		_pool(self.a, interview=0)
		_pool(self.b, interview=0)
		_selection(_job(), [self.b, self.c, self.d])
		self.assertTrue(all(not u["in_pool"] for u in get_panel_options()))

		# Once someone is in the interview pool, new panellists must be.
		_pool(self.c, shortlist=0)
		self.assertTrue(next(u for u in get_panel_options() if u["name"] == self.c)["in_pool"])
		self.assertRaises(frappe.ValidationError, _selection, _job(), [self.b, self.c, self.d])

	def test_inactive_or_disabled_entries_do_not_count(self):
		_pool(self.a, active=0)
		_pool(self.b)
		frappe.db.set_value("User", self.b, "enabled", 0)
		_shortlisting(_job(), [self.c, self.d])  # no usable entry: pool not in use

	def test_hr_assessors_use_the_interview_pool(self):
		_pool(self.a, shortlist=0)
		interview = frappe.new_doc("Interview")
		interview.round_type = "HR Interaction"
		interview.append("hr_assessors", {"assessor": self.c})
		self.assertRaises(frappe.ValidationError, interview.validate_hr_assessors)
		interview.hr_assessors = []
		interview.append("hr_assessors", {"assessor": self.a})
		interview.validate_hr_assessors()

	def test_pool_entry_rules(self):
		self.assertRaises(frappe.ValidationError, _pool, self.a, shortlist=0, interview=0)
		self.assertRaises(frappe.ValidationError, _pool, "Administrator")
		_pool(self.a)
		self.assertRaises(frappe.DuplicateEntryError, _pool, self.a)


class TestCommitteeEmailJDLink(IntegrationTestCase):
	def setUp(self):
		frappe.set_user("Administrator")
		frappe.db.delete(POOL)
		self.member = _user("member", "Pathways Shortlisting Committee Member")
		self.outsider = _user("outsider", "Pathways Shortlisting Committee Member")
		self.job = _job("JD Link Post")
		committee = frappe.get_doc(
			{"doctype": "Shortlisting Committee", "job_opening": self.job, "members": [{"member": self.member}]}
		)
		committee.flags.ignore_validate = True
		committee.insert(ignore_permissions=True)

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.local.response = frappe._dict()

	def _attach_jd(self, attached_to=None):
		file = frappe.get_doc(
			{
				"doctype": "File", "file_name": "pool-test-jd.txt", "is_private": 1, "content": b"Test JD: eligibility criteria",
				"attached_to_doctype": "Job Opening", "attached_to_name": attached_to or self.job,
			}
		).insert(ignore_permissions=True)
		frappe.db.set_value("Job Opening", self.job, "jd_attachment", file.file_url)
		return file

	def _open(self, user):
		frappe.local.response = frappe._dict()
		frappe.set_user(user)
		try:
			open_job_description(self.job)
			return frappe.local.response
		finally:
			frappe.set_user("Administrator")

	def test_member_sees_the_jd_inline(self):
		self._attach_jd()
		response = self._open(self.member)
		self.assertEqual(response.type, "download")
		self.assertEqual(response.display_content_as, "inline")
		self.assertEqual(frappe.safe_decode(response.filecontent), "Test JD: eligibility criteria")

	def test_guest_is_sent_to_login_and_back(self):
		self._attach_jd()
		response = self._open("Guest")
		self.assertEqual(response.type, "redirect")
		self.assertTrue(response.location.startswith("/login?redirect-to="))
		self.assertIn("open_job_description", response.location)
		self.assertFalse(response.get("filecontent"))

	def test_other_jobs_committee_cannot_open_it(self):
		self._attach_jd()
		self.assertRaises(frappe.PermissionError, self._open, self.outsider)

	def test_no_jd_falls_back_to_the_posting(self):
		from pathways.pathways.doctype.job_opening.job_opening import get_advertisement_url

		response = self._open(self.member)
		self.assertEqual(response.type, "redirect")
		self.assertEqual(response.location, get_advertisement_url(self.job))

	def test_invitation_links_here_to_the_jd(self):
		from pathways.patches.v1_0 import committee_email_jd_link

		context = job_email_context(frappe.get_doc("Job Opening", self.job))
		self.assertIn(f"open_job_description?job_opening={self.job}", context["jd_view_link"])

		# The patch moves a stored template from the posting link to the JD link, once.
		template = frappe.get_doc("Email Template", "Shortlisting Committee Invitation")
		# As saved from Desk: the editor adds rel="noopener noreferrer".
		template.response = template.response.replace("{{ jd_view_link }}", "{{ posting_link }}")
		self.assertIn('available <a href="{{ posting_link }}"', template.response)
		template.save(ignore_permissions=True)
		committee_email_jd_link.execute()
		committee_email_jd_link.execute()  # idempotent

		body = frappe.render_template(template_body(frappe.get_doc("Email Template", "Shortlisting Committee Invitation")), {**context, "recipient_name": "X", "application_count": 3, "ratio": 5})
		self.assertIn(f'href="{context["jd_view_link"]}"', body)
		self.assertNotIn(f'href="{context["posting_link"]}"', body)
