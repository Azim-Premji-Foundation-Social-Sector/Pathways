# Copyright (c) 2026, NLSIU and contributors
# For license information, please see license.txt

"""Master Setup registry and the integrity guards that apply to it.

Master Setup is an access layer over EXISTING master DocTypes — it never
owns data of its own. Every master shown on the /pathways/master-setup
page, and every guard below, is driven by MASTER_SETUP. To add a master,
append one entry to the right category; nothing else needs to change.

Entry keys:
	doctype       (required) existing DocType to surface
	label         plural card title
	singular      used in "Add <singular>" / error messages (default: doctype)
	description   one-line card description
	icon          feather icon name
	keywords      extra search terms for the landing-page search
	unique_fields fields that together must be unique — only needed for
	              hash-named masters; field-named masters are already
	              unique through their primary key.

Access comes only from Frappe Role Permissions (Role Permission Manager /
Pathways > Roles & Permissions) — no role names are checked here:
	read          the master is listed in Master Setup (and the Master
	              Setup menu appears once any master is readable)
	write/create  it can be edited / added; otherwise it opens read-only
	delete        it can be deleted
"""

import frappe
from frappe import _

MASTER_SETUP = [
	{
		"key": "organisation",
		"label": "Organisation",
		"masters": [
			{
				"doctype": "Pathways Department",
				"label": "Departments",
				"singular": "Department",
				"description": "Manage university departments.",
				"icon": "layers",
				"keywords": ["centre", "school", "unit", "office"],
			},
			{
				"doctype": "Pathways Designation",
				"label": "Designations",
				"singular": "Designation",
				"description": "Manage job designations.",
				"icon": "user",
				"keywords": ["post", "pay level", "employment type"],
			},
			{
				"doctype": "Position",
				"label": "Positions",
				"singular": "Position",
				"description": "Manage posts by job code, with their default application form.",
				"icon": "briefcase",
				"keywords": ["job code", "post", "role", "hiring manager", "eligibility", "screening"],
			},
		],
	},
	{
		"key": "recruitment",
		"label": "Recruitment",
		"masters": [
			{
				"doctype": "Recruitment Track",
				"label": "Recruitment Tracks",
				"singular": "Recruitment Track",
				"description": "Manage recruitment tracks such as Faculty, Staff and Research.",
				"icon": "git-branch",
				"keywords": ["job category", "category", "teaching", "non-teaching", "faculty", "staff"],
			},
			{
				"doctype": "Candidate Source",
				"label": "Recruitment Sources",
				"singular": "Candidate Source",
				"description": "Manage candidate and application sources.",
				"icon": "share-2",
				"keywords": ["candidate source", "referral", "channel", "advertisement"],
			},
			{
				"doctype": "Approval Chain Template",
				"label": "Approval Chains",
				"singular": "Approval Chain Template",
				"description": "Manage green sheet approval sequences per track.",
				"icon": "list",
				"keywords": ["approval", "green sheet", "workflow", "approver"],
			},
		],
	},
	{
		"key": "interview_selection",
		"label": "Interview & Selection",
		"masters": [
			{
				"doctype": "Scoring Rubric Template",
				"label": "Scoring Rubrics",
				"singular": "Scoring Rubric Template",
				"description": "Manage shortlisting and interview scoring criteria.",
				"icon": "clipboard",
				"keywords": ["interview", "shortlisting", "selection", "stage", "round", "criteria", "score"],
			},
			{
				"doctype": "Committee Pool Member",
				"label": "Committee & Interviewer Pool",
				"singular": "Pool Member",
				"description": "People who can be picked for shortlisting committees and interview panels.",
				"icon": "users",
				"keywords": ["committee", "shortlisting", "interviewer", "panel", "panellist", "selection", "assessor", "expert", "pool"],
			},
			{
				"doctype": "Reference Check Template",
				"label": "Reference Check Templates",
				"singular": "Reference Check Template",
				"description": "Manage the questions referees answer, per track.",
				"icon": "phone-call",
				"keywords": ["reference", "referee", "background", "questions", "verification"],
			},
			{
				"doctype": "Appointment Order Template",
				"label": "Appointment Order Templates",
				"singular": "Appointment Order Template",
				"description": "Manage appointment order letters by track and employment type.",
				"icon": "file-text",
				"keywords": ["offer", "appointment", "letter", "order", "template", "joining"],
			},
		],
	},
	{
		"key": "candidate_documents",
		"label": "Candidate & Documents",
		"masters": [
			{
				"doctype": "Document Type Master",
				"label": "Document Types",
				"singular": "Document Type",
				"description": "Manage documents required from candidates.",
				"icon": "file",
				"keywords": ["document", "onboarding", "upload", "attachment"],
			},
		],
	},
]

# Link fields that must not be pointed at an inactive master when they are
# set or changed. Deliberately an explicit list: fields copied from an
# upstream record (e.g. Employee.department from its Job Opening) are left
# out so an in-flight recruitment never breaks when a master is retired.
INACTIVE_LINK_GUARDS = {
	"Job Opening": ["position", "track", "department", "designation"],
	"Position": ["track", "department", "designation", "reports_to"],
	"Application": ["source"],
	"Pathways Department": ["parent_department"],
	"Pathways Designation": ["track"],
	"Document Type Master": ["track"],
	"Scoring Rubric Template": ["track", "position"],
	"Approval Chain Template": ["track"],
	"Appointment Order Template": ["track"],
	"Offer Appointment Order": ["appointment_order_template"],
	"Reference Check Template": ["track"],
}


def get_master(doctype):
	for category in MASTER_SETUP:
		for master in category["masters"]:
			if master["doctype"] == doctype:
				return master
	return None


def get_active_field(meta):
	"""(fieldname, value-meaning-active) for whichever activation flag the
	DocType already has — reused as-is, never added."""
	for fieldname, active_value in (("is_active", 1), ("enabled", 1), ("disabled", 0)):
		if meta.has_field(fieldname):
			return fieldname, active_value
	return None, None


def can_view(doctype):
	if not frappe.db.exists("DocType", doctype):
		return False
	return bool(frappe.has_permission(doctype, "read"))


def can_manage(doctype):
	if not frappe.db.exists("DocType", doctype):
		return False
	return frappe.has_permission(doctype, "write") or frappe.has_permission(doctype, "create")


def _singular(master):
	return master.get("singular") or master["doctype"]


def _skip_guards():
	flags = frappe.flags
	return flags.in_install or flags.in_uninstall or flags.in_migrate or flags.in_patch or flags.in_import


def validate(doc, method=None):
	"""doc_events["*"]["validate"] — cheap dict lookups for unrelated DocTypes."""
	if _skip_guards():
		return
	_prevent_duplicate_master(doc)
	_prevent_inactive_references(doc)


def _prevent_duplicate_master(doc):
	master = get_master(doc.doctype)
	if not master or not master.get("unique_fields"):
		return

	filters = {f: (doc.get(f) or "").strip() for f in master["unique_fields"]}
	filters["name"] = ["!=", doc.name]
	if frappe.db.exists(doc.doctype, filters):
		labels = ", ".join(_(doc.meta.get_label(f)) for f in master["unique_fields"])
		frappe.throw(
			_("This {0} already exists (same {1}).").format(_(_singular(master)), labels),
			frappe.DuplicateEntryError,
			title=_("Duplicate Record"),
		)


def _prevent_inactive_references(doc):
	fieldnames = INACTIVE_LINK_GUARDS.get(doc.doctype)
	if not fieldnames:
		return

	before = doc.get_doc_before_save()
	for fieldname in fieldnames:
		value = doc.get(fieldname)
		if not value or (before and before.get(fieldname) == value):
			continue

		df = doc.meta.get_field(fieldname)
		if not df or df.fieldtype != "Link":
			continue

		active_field, active_value = get_active_field(frappe.get_meta(df.options))
		if not active_field:
			continue

		if frappe.db.get_value(df.options, value, active_field) != active_value:
			master = get_master(df.options)
			label = _(_singular(master) if master else df.options)
			frappe.throw(
				_("{0} '{1}' is inactive and cannot be used. Choose an active {0} or reactivate it in Master Setup.").format(
					label, value
				),
				title=_("Inactive {0}").format(label),
			)


def on_trash(doc, method=None):
	"""doc_events["*"]["on_trash"] — runs before Frappe's own link check, so
	in-use masters get an actionable message instead of the generic
	"linked with" error. Frappe's check still runs afterwards regardless."""
	if _skip_guards():
		return

	master = get_master(doc.doctype)
	if not master:
		return

	from frappe.desk.form.linked_with import get_linked_docs, get_linked_doctypes

	links = get_linked_docs(doc.doctype, doc.name, get_linked_doctypes(doc.doctype))
	# Logs and bookkeeping (e.g. User Activity Log) don't stop a delete in
	# Frappe's own check either.
	ignored = set(frappe.get_hooks("ignore_links_on_delete"))
	first = None
	for reference_doctype, found in links.items():
		if reference_doctype in ignored:
			continue
		# Frappe 16.61+: {"docs": [...], "hidden_count": n}; older: [...].
		docs = (found.get("docs") or []) if isinstance(found, dict) else (found or [])
		hidden = found.get("hidden_count") if isinstance(found, dict) else 0
		if docs or hidden:
			first = (reference_doctype, docs[0].get("name") if docs else None)
			break
	if not first:
		return

	reference_doctype, reference_name = first
	example = f"{_(reference_doctype)} {reference_name}" if reference_name else _(reference_doctype)
	message = _("This {0} is currently used by existing recruitment records (for example, {1}) and cannot be deleted.").format(
		_(_singular(master)), example
	)
	if get_active_field(doc.meta)[0]:
		message += " " + _("You can deactivate it instead.")

	frappe.throw(message, frappe.LinkExistsError, title=_("Cannot Delete"))
