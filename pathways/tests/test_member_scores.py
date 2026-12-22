# Copyright (c) 2026, NLSIU and contributors
# For license information, please see license.txt

"""Each shortlisting committee member scores a candidate; the panel's
decision (any member may record it) carries the members' average."""

import frappe
from frappe.tests import IntegrationTestCase

from pathways.api import scoring, shortlisting_report
from pathways.patches.v1_0 import admin_shortlisting_criteria, panel_scores_to_member_scores
from pathways.utils.rubric import get_rubric_name, rubric_in_use

ROLE = "Pathways Shortlisting Committee Member"
MEMBER = "Shortlisting Member Score"


def _user(label):
	email = f"member-score-{label}-{frappe.generate_hash(length=6)}@example.com"
	frappe.get_doc({"doctype": "User", "email": email, "first_name": label.title(), "user_type": "System User", "send_welcome_email": 0}).insert(ignore_permissions=True)
	frappe.get_doc("User", email).add_roles(ROLE)
	return email


def _job(title):
	job = frappe.get_doc(
		{
			"doctype": "Job Opening", "job_title": title, "track": "Admin", "employment_type": "Permanent", "vacancies": 1,
			"department": frappe.db.get_value("Pathways Department", {}, "name"),
		}
	)
	job.flags.ignore_mandatory = True
	job.insert(ignore_permissions=True)
	return job.name


def _committee(job, members):
	doc = frappe.get_doc({"doctype": "Shortlisting Committee", "job_opening": job, "members": [{"member": m} for m in members]})
	doc.flags.ignore_validate = True
	doc.insert(ignore_permissions=True)
	return doc.name


def _application(job, name="Member Score Candidate"):
	candidate = frappe.get_doc(
		{
			"doctype": "Candidate", "full_name": name, "email": f"ms-cand-{frappe.generate_hash(length=6)}@example.com",
			"mobile_number": "95" + frappe.generate_hash(length=8).translate(str.maketrans("abcdef", "123456"))[:8],
		}
	)
	candidate.flags.ignore_validate = True
	candidate.insert(ignore_permissions=True)
	app = frappe.get_doc({"doctype": "Application", "candidate": candidate.name, "job_opening": job})
	app.flags.ignore_validate = True
	app.flags.ignore_mandatory = True
	app.insert(ignore_permissions=True)
	frappe.db.set_value("Application", app.name, {"status": "Under Review", "eligibility_status": "Eligible"})
	return app.name


class TestMemberScores(IntegrationTestCase):
	def setUp(self):
		frappe.set_user("Administrator")
		admin_shortlisting_criteria.execute()  # Education, SOP, Overall: best 4 each
		self.a, self.b, self.outsider = _user("asha"), _user("bala"), _user("outsider")
		self.job = _job("Member Score Post")
		self.committee = _committee(self.job, [self.a, self.b])
		_committee(_job("Member Score Other Post"), [self.outsider])
		self.app = _application(self.job)
		self.labels = [c["criterion_label"] for c in scoring.get_rubric_for_job_opening(self.job, "Shortlisting")["criteria"]]
		self.assertEqual(len(self.labels), 3)

	def tearDown(self):
		frappe.set_user("Administrator")

	def _as(self, user, fn, *args, **kwargs):
		frappe.set_user(user)
		try:
			return fn(*args, **kwargs)
		finally:
			frappe.set_user("Administrator")

	def _criteria(self, *scores):
		return [{"criterion_label": lb, "score_given": s} for lb, s in zip(self.labels, scores, strict=False)]

	def _save(self, user, *scores, app=None):
		return self._as(user, scoring.save_my_shortlisting_score, app or self.app, self._criteria(*scores))

	def test_member_saves_own_score_without_changing_status(self):
		result = self._save(self.a, 3, 2, 4)
		self.assertEqual(result["total_score"], 9)
		self.assertEqual(frappe.db.get_value("Application", self.app, "status"), "Under Review")
		self.assertFalse(frappe.db.exists("Shortlisting Score", {"application": self.app}))

		review = self._as(self.a, scoring.get_application_for_review, self.app)
		self.assertEqual(review["my_score"]["total"], 9)
		self.assertEqual(review["average"]["total"], 9)
		self.assertEqual(review["average"]["count"], 1)
		scored = {m["member"]: m["scored"] for m in review["committee_members"]}
		self.assertEqual(scored, {self.a: True, self.b: False})

		self._save(self.a, 4, 4, 4)  # saving again updates, never duplicates
		self.assertEqual(frappe.db.count(MEMBER, {"application": self.app}), 1)

	def test_decision_carries_average_and_follows_later_scores(self):
		self._save(self.a, 3, 2, 4)
		self._save(self.b, 2, 3, 3)
		result = self._as(self.a, scoring.submit_shortlisting_score, self.app, self.committee, 1, "Strong on SOP")
		# A shortlister is not told the status (permissions.status_hidden_jobs); it moved all the same.
		self.assertTrue(result["status_hidden"])
		self.assertNotIn("status", result)
		self.assertEqual(frappe.db.get_value("Application", self.app, "status"), "Shortlisted")
		decision = frappe.get_doc("Shortlisting Score", {"application": self.app})
		self.assertEqual({c.criterion_label: c.score_given for c in decision.criteria}, dict(zip(self.labels, [2.5, 2.5, 3.5], strict=True)))
		self.assertEqual(decision.total_score, 8.5)

		# Bala revises: the decision's average follows; the decision stays.
		self._save(self.b, 4, 4, 4)
		decision.reload()
		self.assertEqual(decision.total_score, 10.5)
		self.assertEqual(decision.is_shortlisted, 1)
		self.assertEqual(frappe.db.get_value("Application", self.app, "status"), "Shortlisted")

	def test_any_member_records_decision_with_own_scores(self):
		# Scores sent with the decision are the caller's own member score.
		self._as(self.b, scoring.submit_shortlisting_score, self.app, self.committee, 0, "Below the bar", self._criteria(1, 1, 2))
		self.assertEqual(frappe.db.get_value(MEMBER, {"application": self.app, "member": self.b}, "total_score"), 4)
		self.assertEqual(frappe.db.get_value("Application", self.app, "status"), "Not Selected")

	def test_members_write_only_their_own_score(self):
		self._save(self.a, 3, 3, 3)
		doc = frappe.get_doc(MEMBER, {"application": self.app, "member": self.a})
		frappe.set_user(self.b)
		try:
			self.assertTrue(doc.has_permission("read"))
			self.assertFalse(doc.has_permission("write"))
			rows = frappe.get_list(MEMBER, filters={"application": self.app}, pluck="member")
			self.assertEqual(rows, [self.a])
		finally:
			frappe.set_user("Administrator")
		self.assertRaises(frappe.PermissionError, self._save, self.outsider, 3, 3, 3)
		frappe.set_user(self.outsider)
		try:
			self.assertEqual(frappe.get_list(MEMBER, filters={"application": self.app}), [])
		finally:
			frappe.set_user("Administrator")

	def test_invalid_scores_refused(self):
		self.assertRaises(frappe.ValidationError, self._as, self.a, scoring.save_my_shortlisting_score, self.app, self._criteria(3, 2))
		self.assertRaises(frappe.ValidationError, self._save, self.a, 3, 2, 9)  # above the best score of 4
		self.assertRaises(frappe.ValidationError, self._save, self.a, 3, 2, -1)
		self.assertRaises(frappe.ValidationError, self._save, self.a, 3, "x", 1)
		frappe.db.set_value("Application", self.app, "eligibility_status", "Pending")
		self.assertRaises(frappe.ValidationError, self._save, self.a, 3, 2, 1)
		self.assertFalse(frappe.db.exists(MEMBER, {"application": self.app}))

	def test_sheet_shows_members_and_average(self):
		self._save(self.a, 3, 2, 4)
		self._save(self.b, 2, 3, 3)
		report = self._as(self.a, shortlisting_report.get_shortlisting_report, self.job)
		row = next(r for r in report["scoring"]["rows"] if r["application"] == self.app)
		self.assertEqual([m["total"] for m in row["members"]], [9, 8])
		self.assertEqual(row["average"]["total"], 8.5)
		self.assertIsNone(row["decision"])
		self.assertEqual(len(report["scoring"]["committee"]), 2)
		titles = [s["title"] for s in report["sheets"]]
		self.assertIn("Member Scores", titles)
		# Before a decision the official sheet already shows the average.
		main = report["sheets"][0]
		total_col = next(i for i, c in enumerate(main["columns"]) if c.startswith("TOTAL SCORE"))
		main_row = next(r for r in main["rows"] if r[3] == "Member Score Candidate")
		self.assertEqual(main_row[total_col], 8.5)

	def test_scores_lock_rubric_before_decision(self):
		self._save(self.a, 1, 1, 1)
		rubric = frappe.db.get_value(MEMBER, {"application": self.app}, "rubric")
		self.assertEqual(rubric_in_use(self.job, "Shortlisting"), rubric)
		self.assertEqual(get_rubric_name(self.job, "Shortlisting"), rubric)

	def test_patch_keeps_old_panel_score(self):
		rubric = get_rubric_name(self.job, "Shortlisting")
		decision = frappe.get_doc(
			{
				"doctype": "Shortlisting Score", "application": self.app, "shortlisting_committee": self.committee,
				"rubric": rubric, "is_shortlisted": 1, "remarks": "Panel agreed",
				"criteria": [{"criterion_label": lb, "max_score": 4, "score_given": s} for lb, s in zip(self.labels, [4, 3, 2], strict=True)],
			}
		).insert(ignore_permissions=True)
		panel_scores_to_member_scores.execute()
		panel_scores_to_member_scores.execute()  # idempotent
		rows = frappe.get_all(MEMBER, filters={"application": self.app}, fields=["member", "total_score", "recorded_as_panel"])
		self.assertEqual(len(rows), 1)
		self.assertEqual(rows[0].total_score, decision.total_score)
		self.assertEqual(rows[0].recorded_as_panel, 1)
		self.assertEqual(rows[0].member, "Administrator")
