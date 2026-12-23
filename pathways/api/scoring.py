# Copyright (c) 2026, NLSIU and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from pathways.utils.db import commit


@frappe.whitelist()
def get_application_for_review(application: str):
	"""Full application detail for a shortlisting/selection committee
	member — candidate profile, CV/SOP, qualifications, and any score
	already submitted. Deliberately separate from
	pathways.api.application.get_application_status, which is the
	candidate-facing view and excludes exactly this data.

	frappe.get_doc() does not auto-check permissions on read (unlike
	doc.save() for writes) — the explicit check below is what actually
	restricts this to a privileged role or a committee member assigned
	to this application's job opening, via has_application_permission
	in permissions.py.
	"""
	app = frappe.get_doc("Application", application)
	app.check_permission("read")

	candidate = frappe.get_doc("Candidate", app.candidate)

	shortlisting_committee = frappe.db.get_value(
		"Shortlisting Committee", {"job_opening": app.job_opening}, "name"
	)
	existing_score = None
	if shortlisting_committee:
		existing_score_name = frappe.db.exists(
			"Shortlisting Score", {"application": application, "shortlisting_committee": shortlisting_committee}
		)
		if existing_score_name:
			score_doc = frappe.get_doc("Shortlisting Score", existing_score_name)
			existing_score = {
				"is_shortlisted": score_doc.is_shortlisted,
				"remarks": score_doc.remarks,
				"criteria": [
					{
						"criterion_label": row.criterion_label,
						"max_score": row.max_score,
						"score_given": row.score_given,
					}
					for row in score_doc.criteria
				],
			}

	return {
		**_member_scoring(app, shortlisting_committee),
		"name": app.name,
		"application_id": app.application_id,
		"job_opening": app.job_opening,
		"track": app.track,
		**_status_for(app),
		"shortlisting_committee": shortlisting_committee,
		"eligibility_status": app.eligibility_status or "Pending",
		"eligibility_reason": app.eligibility_reason,
		"eligibility_checked_by": frappe.utils.get_fullname(app.eligibility_checked_by) if app.eligibility_checked_by else None,
		"eligibility_checked_on": app.eligibility_checked_on,
		"can_mark_eligibility": can_shortlist(app.job_opening),
		# Lets the score panel offer to set up the committee in place.
		"can_create_committee": not shortlisting_committee and bool(frappe.has_permission("Shortlisting Committee", "create")),
		"existing_shortlisting_score": existing_score,
		"candidate": {
			"full_name": candidate.full_name,
			"email": candidate.email,
			"gender": candidate.gender,
			"category": candidate.category,
		},
		"current_salary": app.current_salary,
		"expected_salary": app.expected_salary,
		"earliest_doj": app.earliest_doj,
		"resume_attachment": app.resume_attachment,
		"sop_attachment": app.sop_attachment,
		"qualifications": [
			{
				"degree_level": row.degree_level,
				"degree_name": row.degree_name,
				"institution": row.institution or row.other_institution,
				"year_of_graduation": row.year_of_graduation,
				"percentage_or_cgpa": row.percentage_or_cgpa,
				"specialization": row.specialization,
			}
			for row in app.qualifications
		],
		"employment_history": [
			{
				"designation": row.designation,
				"employer_name": row.employer_name,
				"from_date": row.from_date,
				"to_date": row.to_date,
			}
			for row in app.employment_history
		],
		"publications": [
			{"title": row.title, "journal_name": row.journal_name, "pdf_attachment": row.pdf_attachment}
			for row in app.publications
		],
	}


def _member_scoring(app, committee):
	"""Each member's scores, the caller's own, their average and who on the
	committee has scored. Only for those who may shortlist this job."""
	from pathways.utils.member_scores import average, rubric_criteria, scores_for
	from pathways.utils.rubric import get_rubric_name

	empty = {"member_scores": [], "my_score": None, "average": None, "committee_members": [], "can_score": False}
	if not committee or not can_shortlist(app.job_opening):
		return empty
	user = frappe.session.user
	members = scores_for([app.name]).get(app.name) or []
	rubric = frappe.db.get_value("Shortlisting Score", {"application": app.name}, "rubric") or get_rubric_name(
		app.job_opening, "Shortlisting"
	)
	scored = {m["member"] for m in members}
	roster = frappe.get_all(
		"Committee Member Row",
		filters={"parenttype": "Shortlisting Committee", "parent": committee},
		fields=["member"],
		order_by="idx asc",
	)
	return {
		"member_scores": members,
		"my_score": next((m for m in members if m["member"] == user), None),
		"average": average(members, rubric_criteria(rubric)),
		"committee_members": [
			{"member": r.member, "member_name": frappe.utils.get_fullname(r.member), "scored": r.member in scored}
			for r in roster
		],
		"can_score": True,
	}


@frappe.whitelist()
def get_rubric_for_job_opening(job_opening: str, stage: str):
	"""The rubric this job is scored on at the stage: see pathways.utils.rubric."""
	from pathways.utils.rubric import get_rubric

	rubric = get_rubric(job_opening, stage)
	if not rubric:
		return None
	return {
		"name": rubric.name,
		"position": rubric.position,
		"scoring_mode": rubric.scoring_mode,
		"pass_threshold_percent": rubric.pass_threshold_percent,
		"max_total_score": rubric.max_total_score,
		"criteria": [
			{"criterion_label": row.criterion_label, "max_score": row.max_score, "guidance_text": row.guidance_text}
			for row in rubric.criteria
		],
	}


def _scoring_context(application, shortlisting_committee=None):
	"""(job_opening, committee) for scoring an application: it must be
	eligible and its job must have a shortlisting committee."""
	if not isinstance(application, str) or not frappe.db.exists("Application", application):
		frappe.throw(_("Application {0} not found.").format(application), frappe.DoesNotExistError)
	job_opening, eligibility = frappe.db.get_value("Application", application, ["job_opening", "eligibility_status"])
	if eligibility != "Eligible":
		frappe.throw(
			_("Mark the candidate eligible before scoring: shortlisting is done only from the eligible pool."),
			title=_("Eligibility Check Pending") if eligibility != "Not Eligible" else _("Candidate Not Eligible"),
		)
	if not shortlisting_committee:
		shortlisting_committee = frappe.db.get_value("Shortlisting Committee", {"job_opening": job_opening}, "name")
	if not shortlisting_committee:
		frappe.throw(
			_(
				"No Shortlisting Committee has been set up for Job Opening {0}. "
				"Create one (with its members) before recording shortlisting scores."
			).format(job_opening),
			title=_("Shortlisting Committee Missing"),
		)
	return job_opening, shortlisting_committee


@frappe.whitelist()
def submit_shortlisting_score(application: str, shortlisting_committee: str, is_shortlisted: bool, remarks: str, criteria: list | str | None = None):
	"""The panel's decision (Shortlisted yes/no + remarks), recorded by any
	committee member. Scores sent along are saved as the caller's own member
	score; the decision then carries the average of all members' scores."""
	from pathways.utils.member_scores import set_average, upsert_member_score

	if isinstance(criteria, str):
		criteria = frappe.parse_json(criteria)
	job_opening, shortlisting_committee = _scoring_context(application, shortlisting_committee)

	existing = frappe.db.exists("Shortlisting Score", {"application": application})
	score = frappe.get_doc("Shortlisting Score", existing) if existing else frappe.new_doc("Shortlisting Score")

	score.application = application
	score.shortlisting_committee = shortlisting_committee
	score.is_shortlisted = is_shortlisted
	score.remarks = remarks

	# A saved score keeps its own rubric; a new one takes the job's.
	from pathways.utils.rubric import get_rubric_name

	score.rubric = score.rubric or get_rubric_name(job_opening, "Shortlisting")

	# check_permission reads shortlisting_committee off the doc, so it only
	# works once that field is set above — this is what actually restricts
	# submission to a member of THIS job opening's committee (has_permission
	# hook in permissions.py), not just anyone holding the committee role.
	score.check_permission("write" if existing else "create")

	if criteria:
		# Rows and best scores come from the rubric, only the scores from
		# the client, so a request can't raise a criterion's maximum.
		upsert_member_score(application, shortlisting_committee, score.rubric, criteria)
	# The decision shows the members' average (unchanged when nobody scored).
	set_average(score)

	if existing:
		score.save(ignore_permissions=True)
	else:
		score.insert(ignore_permissions=True)

	status = apply_shortlisting_decision(score)
	commit()
	return {"name": score.name, **_status_for(frappe._dict(job_opening=job_opening, status=status))}


@frappe.whitelist(methods=["POST"])
def save_my_shortlisting_score(application: str, criteria: str | list, remarks: str | None = None):
	"""A committee member saves their own rubric scores for a candidate. The
	decision (Shortlist / Reject) is separate; the application's status does
	not change here. A decision already recorded picks up the new average."""
	from pathways.utils.member_scores import refresh_decision, rubric_criteria, upsert_member_score
	from pathways.utils.rubric import get_rubric_name

	job_opening, committee = _scoring_context(application)
	if not can_shortlist(job_opening):
		frappe.throw(_("Only the shortlisting committee for this job can score its candidates."), frappe.PermissionError)
	rubric = frappe.db.get_value("Shortlisting Score", {"application": application}, "rubric") or get_rubric_name(
		job_opening, "Shortlisting"
	)
	if not rubric_criteria(rubric):
		frappe.throw(_("This job's shortlisting rubric has no criteria to score."))
	doc = upsert_member_score(application, committee, rubric, criteria, remarks=remarks)
	refresh_decision(application)
	commit()
	return {"name": doc.name, "total_score": doc.total_score}


# Statuses a shortlisting decision may move an application out of: once a
# candidate is past shortlisting (interview, offer...), re-scoring never
# pulls them back.
SHORTLISTING_STAGE = ("Submitted", "Under Review", "Shortlisted", "Not Selected")


def apply_shortlisting_decision(score):
	"""The committee's decision sets the application's status:
	Shortlist -> Shortlisted, Reject -> Not Selected. Returns the status."""
	app = frappe.get_doc("Application", score.application)
	decision = "Shortlisted" if frappe.utils.cint(score.is_shortlisted) else "Not Selected"
	if app.status not in SHORTLISTING_STAGE or app.status == decision:
		return app.status

	previous = app.status
	app.status = decision
	# The committee member deciding may not have write access to the
	# Application itself; the decision is theirs to make.
	app.save(ignore_permissions=True)
	scored = " " + _("(score {0})").format(frappe.format(score.get("total_score"))) if score.get("criteria") else ""
	app.add_comment(
		"Info",
		_("Shortlisting decision by {0}: {1}{2}. Status changed from {3} to {4}.").format(
			frappe.utils.get_fullname(frappe.session.user),
			_("Shortlisted") if decision == "Shortlisted" else _("Rejected"),
			scored,
			previous,
			decision,
		)
		+ (f" {_('Remarks')}: {frappe.utils.escape_html(score.remarks)}" if score.remarks else ""),
	)
	_candidate_event("candidate_shortlisted" if decision == "Shortlisted" else "candidate_not_shortlisted", app)
	return app.status


def _committee_size():
	settings = frappe.get_cached_doc("Pathways Settings")
	return settings.min_shortlisting_committee_size or 2, settings.max_shortlisting_committee_size or 3


@frappe.whitelist()
def get_committee_options():
	"""Staff who can sit on a shortlisting committee, and the size limits —
	for the "Set up committee" dialog on the application page."""
	if not frappe.has_permission("Shortlisting Committee", "create"):
		frappe.throw(_("You cannot set up shortlisting committees."), frappe.PermissionError)
	minimum, maximum = _committee_size()
	users = frappe.get_all(
		"User",
		filters={"enabled": 1, "user_type": "System User", "name": ["not in", ["Guest"]]},
		fields=["name", "full_name", "email"],
		order_by="full_name asc",
	)
	from pathways.utils.committee_pool import mark_pool

	# Everyone stays in the list (names of current members); the dialog
	# offers only pool members while pool_active.
	pool_active = mark_pool(users, "shortlist")
	return {"min": minimum, "max": maximum, "users": users, "pool_active": pool_active}


def _member_rows(members, previous=None):
	"""Committee Member Rows from the dialog's members: user IDs, or
	{member, designation_label, is_external_expert} as the Selection
	Committee sends. A bare user ID keeps the role it had (previous:
	{user: row})."""
	if isinstance(members, str):
		members = frappe.parse_json(members)
	rows, seen = [], set()
	for m in members or []:
		entry = m if isinstance(m, dict) else {"member": m}
		user = (entry.get("member") or "").strip()
		if not user or user in seen:
			continue
		seen.add(user)
		old = (previous or {}).get(user)
		if isinstance(m, dict):
			label = (entry.get("designation_label") or "").strip() or None
			external = frappe.utils.cint(entry.get("is_external_expert"))
		else:
			label = old.designation_label if old else None
			external = old.is_external_expert if old else 0
		rows.append({"member": user, "designation_label": label, "is_external_expert": external})
	return rows


@frappe.whitelist(methods=["POST"])
def create_shortlisting_committee(
	job_opening: str, members: list | str, office_order_reference: str | None = None, shortlisting_deadline: str | None = None, office_order_attachment: str | None = None
):
	"""Create the job's Shortlisting Committee (workflow step 8: office order
	and deadline). insert() enforces create permission and the committee-size
	rule; after_insert emails every member (committee_assigned)."""
	existing = frappe.db.get_value("Shortlisting Committee", {"job_opening": job_opening}, "name")
	if existing:
		frappe.throw(_("Job Opening {0} already has a Shortlisting Committee ({1}).").format(job_opening, existing))
	doc = frappe.get_doc(
		{
			"doctype": "Shortlisting Committee",
			"job_opening": job_opening,
			"office_order_reference": office_order_reference,
			"office_order_attachment": office_order_attachment or None,
			"shortlisting_deadline": shortlisting_deadline or None,
			"members": _member_rows(members),
		}
	).insert()
	return doc.name


@frappe.whitelist()
def get_shortlisting_committee(job_opening: str):
	"""The job's committee, for editing it in the committee dialog."""
	name = frappe.db.get_value("Shortlisting Committee", {"job_opening": job_opening}, "name")
	if not name:
		return None
	doc = frappe.get_doc("Shortlisting Committee", name)
	doc.check_permission("read")
	return {
		"name": doc.name,
		"members": [row.member for row in doc.members],
		"member_rows": [
			{"member": row.member, "designation_label": row.designation_label, "is_external_expert": row.is_external_expert}
			for row in doc.members
		],
		"office_order_reference": doc.office_order_reference,
		"office_order_attachment": doc.office_order_attachment,
		"shortlisting_deadline": doc.shortlisting_deadline,
		"can_edit": bool(doc.has_permission("write")),
	}


@frappe.whitelist(methods=["POST"])
def update_shortlisting_committee(
	job_opening: str, members: list | str | None = None, office_order_reference: str | None = None, shortlisting_deadline: str | None = None, office_order_attachment: str | None = None
):
	"""Change the committee's members, office order or deadline. save()
	enforces write permission and the size rule; only members who were not
	on the committee before get the committee_assigned invitation."""
	from pathways.utils.communication import job_email_context, send_event

	name = frappe.db.get_value("Shortlisting Committee", {"job_opening": job_opening}, "name")
	if not name:
		frappe.throw(_("Job Opening {0} has no Shortlisting Committee yet.").format(job_opening))
	doc = frappe.get_doc("Shortlisting Committee", name)
	previous = [row.member for row in doc.members]
	if members is not None:
		doc.set("members", _member_rows(members, {row.member: row for row in doc.members}))
	doc.office_order_reference = office_order_reference or None
	doc.office_order_attachment = office_order_attachment or None
	doc.shortlisting_deadline = shortlisting_deadline or None
	doc.save()

	added = [m.member for m in doc.members if m.member not in previous]
	if added:
		job = frappe.get_doc("Job Opening", doc.job_opening)
		context = job_email_context(job)
		context.update(
			{
				"application_count": frappe.db.count("Application", {"job_opening": job.name, "status": ["!=", "Withdrawn"]}),
				"ratio": shortlisting_ratio(job),
				"deadline": frappe.utils.formatdate(doc.shortlisting_deadline) if doc.shortlisting_deadline else "",
			}
		)
		people = frappe.get_all("User", filters={"name": ["in", added], "enabled": 1}, fields=["email", "full_name"])
		# No job_opening: the rule's "the job's committee" would re-invite
		# everyone; only the new members are sent to.
		send_event(
			"committee_assigned",
			"Shortlisting Committee",
			doc.name,
			context,
			recipients=[{"email": p.email, "name": p.full_name} for p in people if p.email],
		)
	return {"name": doc.name, "added": added}


# ------------------------------------------------------------ eligibility
# Workflow step 8: sort eligible candidates first, then shortlist (score)
# only from that pool.


def can_shortlist(job_opening, user=None):
	"""Full access to applications, or a member of this job's committee."""
	from pathways.permissions import has_full_access

	user = user or frappe.session.user
	if has_full_access("Application", user):
		return True
	return bool(
		frappe.db.exists(
			"Shortlisting Committee",
			[["Committee Member Row", "member", "=", user], ["job_opening", "=", job_opening]],
		)
	)


def _set_eligibility(application, eligible, reason=None):
	app = frappe.get_doc("Application", application)
	if not can_shortlist(app.job_opening):
		frappe.throw(_("Only the shortlisting committee for this job can mark eligibility."), frappe.PermissionError)
	eligible = frappe.utils.cint(eligible)
	reason = (reason or "").strip()
	if not eligible and not reason:
		frappe.throw(_("Give the reason the candidate is not eligible."))

	app.eligibility_status = "Eligible" if eligible else "Not Eligible"
	app.eligibility_reason = None if eligible else reason
	app.eligibility_checked_by = frappe.session.user
	app.eligibility_checked_on = frappe.utils.now_datetime()
	# Screening moves on: eligible into review, ineligible out of the pool.
	previous = app.status
	if eligible and app.status == "Submitted":
		app.status = "Under Review"
	elif not eligible and app.status in ("Submitted", "Under Review", "Shortlisted"):
		app.status = "Not Selected"
	app.save(ignore_permissions=True)

	# One Eligibility Check per application holds the latest decision; each
	# change is also noted on the application's timeline below.
	existing = frappe.db.get_value("Eligibility Check", {"application": app.name}, "name")
	check = frappe.get_doc("Eligibility Check", existing) if existing else frappe.new_doc("Eligibility Check")
	check.update(
		{
			"application": app.name,
			"is_eligible": eligible,
			"ineligibility_reason": app.eligibility_reason,
			"checked_by": frappe.session.user,
			"checked_on": app.eligibility_checked_on,
		}
	)
	check.save(ignore_permissions=True)
	note = _("Eligibility check by {0}: {1}.").format(
		frappe.utils.get_fullname(frappe.session.user), _("Eligible") if eligible else _("Not eligible") + f" ({reason})"
	)
	if app.status != previous:
		note += " " + _("Status changed from {0} to {1}.").format(previous, app.status)
	app.add_comment("Info", note)
	if not eligible and app.status != previous:
		_candidate_event("candidate_not_eligible", app)
	return app.status


REGRET_EVENTS = ("candidate_not_eligible", "candidate_not_shortlisted", "shortlisting_regret")


def _candidate_event(event, app):
	from pathways.utils.communication import candidate_email_context, send_event

	if event in REGRET_EVENTS:
		if app.get("regret_sent_on") or not frappe.db.get_value("Recruitment Email Rule", event, "enabled"):
			return
		# One regret per application, however it is sent.
		app.db_set("regret_sent_on", frappe.utils.now_datetime(), update_modified=False)
	context, candidate = candidate_email_context(app)
	send_event(event, "Application", app.name, context, candidate=candidate)


@frappe.whitelist(methods=["POST"])
def set_eligibility(application: str, eligible: bool | int | str, reason: str | None = None):
	status = _set_eligibility(application, eligible, reason)
	job_opening, eligibility = frappe.db.get_value("Application", application, ["job_opening", "eligibility_status"])
	return {**_status_for(frappe._dict(job_opening=job_opening, status=status)), "eligibility_status": eligibility}


def _status_for(app):
	"""{"status": ...}, or {"status_hidden": True} for a shortlister
	(pathways.permissions.status_hidden_jobs)."""
	from pathways.permissions import hides_application_status

	return {"status_hidden": True} if hides_application_status(app.job_opening) else {"status": app.status}


@frappe.whitelist(methods=["POST"])
def bulk_set_eligibility(names: list | str, eligible: bool, reason: str | None = None):
	from pathways.utils.bulk import run_bulk

	return run_bulk(names, lambda name: _set_eligibility(name, eligible, reason))


# ------------------------------------------------------------ regret emails


def _regret_filters(job_opening):
	# Out of the pool at screening: not eligible, or rejected by the committee.
	return {"job_opening": job_opening, "status": "Not Selected", "regret_sent_on": ["is", "not set"]}


def regret_pending(job_opening):
	from collections import Counter

	rows = frappe.get_all("Application", filters=_regret_filters(job_opening), pluck="eligibility_status")
	groups = Counter("not_eligible" if e == "Not Eligible" else "not_shortlisted" for e in rows)
	return {
		"not_eligible": groups.get("not_eligible", 0),
		"not_shortlisted": groups.get("not_shortlisted", 0),
		"sent": frappe.db.count("Application", {"job_opening": job_opening, "regret_sent_on": ["is", "set"]}),
		"enabled": bool(frappe.db.get_value("Recruitment Email Rule", "shortlisting_regret", "enabled")),
	}


@frappe.whitelist(methods=["POST"])
def send_regret_emails(job_opening: str, groups: list | str | None = None):
	"""Workflow: regrets to everyone screened out of a job, sent together.
	groups: ["not_eligible", "not_shortlisted"] (both by default). Applications
	that already had a regret are skipped."""
	from pathways.permissions import hides_application_status

	# Regrets go out on where candidates stand, which committee-only members
	# do not see: recruiters (full access) send them.
	if not can_shortlist(job_opening) or hides_application_status(job_opening):
		frappe.throw(_("Only recruiters can send regret emails."), frappe.PermissionError)
	if not frappe.db.get_value("Recruitment Email Rule", "shortlisting_regret", "enabled"):
		frappe.throw(_("The 'Regret after screening' email is switched off in Email Setup."))
	groups = set(frappe.parse_json(groups) if isinstance(groups, str) else (groups or ["not_eligible", "not_shortlisted"]))

	sent = []
	for row in frappe.get_all("Application", filters=_regret_filters(job_opening), fields=["name", "eligibility_status"]):
		group = "not_eligible" if row.eligibility_status == "Not Eligible" else "not_shortlisted"
		if group not in groups:
			continue
		app = frappe.get_doc("Application", row.name)
		_candidate_event("shortlisting_regret", app)
		app.add_comment("Info", _("Regret email sent by {0}.").format(frappe.utils.get_fullname(frappe.session.user)))
		sent.append(row.name)
	return {"sent": len(sent), "applications": sent}


# ------------------------------------------------------------ 1:N ratio


def shortlisting_ratio(job):
	ratio = frappe.utils.cint(job.get("shortlisting_ratio"))
	return ratio or frappe.utils.cint(frappe.get_cached_doc("Pathways Settings").default_shortlisting_ratio) or 5


def shortlisting_summary(job):
	"""Workflow step 12: shortlist ratio x vacancies, and where the job is."""
	from collections import Counter

	rows = frappe.get_all(
		"Application", filters={"job_opening": job.name, "status": ["!=", "Withdrawn"]}, fields=["name", "status", "eligibility_status"]
	)
	eligibility = Counter(r.eligibility_status or "Pending" for r in rows)
	ratio = shortlisting_ratio(job)
	past_shortlisting = {
		"Shortlisted", "Interview Scheduled", "Interview Completed", "Selected", "Offer Extended",
		"Offer Accepted", "Offer Declined", "Documents Pending", "Documents Verified", "Joined",
	}
	committee = frappe.db.get_value(
		"Shortlisting Committee",
		{"job_opening": job.name},
		["name", "shortlisting_deadline", "office_order_reference", "office_order_attachment"],
		as_dict=True,
	)
	members = []
	if committee:
		members = [
			{"user": m.member, "full_name": frappe.utils.get_fullname(m.member), "designation_label": m.designation_label, "is_external_expert": m.is_external_expert}
			for m in frappe.get_all(
				"Committee Member Row",
				filters={"parent": committee.name, "parenttype": "Shortlisting Committee"},
				fields=["member", "designation_label", "is_external_expert"],
				order_by="idx asc",
			)
		]
	return {
		"ratio": ratio,
		"ratio_is_default": not frappe.utils.cint(job.get("shortlisting_ratio")),
		"target": ratio * frappe.utils.cint(job.vacancies or 1),
		"applications": len(rows),
		"eligible": eligibility.get("Eligible", 0),
		"not_eligible": eligibility.get("Not Eligible", 0),
		"pending": eligibility.get("Pending", 0),
		"shortlisted": sum(1 for r in rows if r.status in past_shortlisting),
		"scored": frappe.db.count("Shortlisting Score", {"application": ["in", [r.name for r in rows]]}) if rows else 0,
		"committee": {**committee, "members": members} if committee else None,
		"can_create_committee": not committee and bool(frappe.has_permission("Shortlisting Committee", "create")),
		"can_edit_committee": bool(committee) and bool(frappe.has_permission("Shortlisting Committee", "write", doc=committee.name)),
		"can_shortlist": can_shortlist(job.name),
		"regret": regret_pending(job.name),
	}
