# Copyright (c) 2026, NLSIU and contributors
# For license information, please see license.txt

"""Master pool of shortlisting committee members and interviewers
(Master Setup > Committee & Interviewer Pool, DocType Committee Pool Member).

A purpose ("shortlist" or "interview") uses the pool once it has at least
one active entry for it whose user is an enabled staff user. Until then
everyone can be picked, as before the pool existed. People already on a
committee (or already an HR assessor) stay when it is edited, even if they
are not in the pool, so existing committees never break."""

import frappe
from frappe import _

POOL = "Committee Pool Member"
PURPOSE_FIELDS = {"shortlist": "can_shortlist", "interview": "can_interview"}


def pool_entries(purpose):
	"""{user: {designation_label, is_external_expert}} of the active pool
	entries for purpose; empty when the pool is not used for it."""
	field = PURPOSE_FIELDS[purpose]
	if not frappe.db.table_exists(POOL):
		return {}
	rows = frappe.get_all(
		POOL,
		filters={"is_active": 1, field: 1},
		fields=["member", "designation_label", "is_external_expert"],
	)
	if not rows:
		return {}
	enabled = set(
		frappe.get_all(
			"User",
			filters={"name": ["in", [r.member for r in rows]], "enabled": 1, "user_type": "System User"},
			pluck="name",
		)
	)
	return {
		r.member: {"designation_label": r.designation_label, "is_external_expert": r.is_external_expert}
		for r in rows
		if r.member in enabled
	}


def mark_pool(users, purpose):
	"""Add the pool flags to a picker's user list (dicts with "name"), in place.
	The list itself is unchanged, so names of people already on a committee
	still show; the dialogs offer only in_pool users while pool_active."""
	entries = pool_entries(purpose)
	for u in users:
		entry = entries.get(u["name"])
		u["in_pool"] = bool(entry)
		if entry:
			u["pool_designation_label"] = entry["designation_label"]
			u["pool_is_external_expert"] = entry["is_external_expert"]
	return bool(entries)


def check_pool_members(users, purpose, keep=(), label=None):
	"""Throw if a user that is not already on the record (keep) is outside
	the pool. No-op while the pool is not used for purpose."""
	entries = pool_entries(purpose)
	if not entries:
		return
	outside = [u for u in dict.fromkeys(users) if u and u not in entries and u not in set(keep)]
	if outside:
		names = ", ".join(frappe.utils.get_fullname(u) or u for u in outside)
		frappe.throw(
			_("Not in the Committee & Interviewer Pool for {0}: {1}. Add them in Master Setup first.").format(
				label or (_("shortlisting") if purpose == "shortlist" else _("interviews")), names
			),
			title=_("Not in the pool"),
		)


def skip_pool_check():
	"""Installs, migrations, patches and imports re-save records as they are."""
	flags = frappe.flags
	return bool(flags.in_install or flags.in_migrate or flags.in_patch or flags.in_import)


def previous_values(doc, table, field):
	"""Values of a child table column as saved before this change."""
	before = doc.get_doc_before_save()
	return [row.get(field) for row in (before.get(table) if before else [])]
