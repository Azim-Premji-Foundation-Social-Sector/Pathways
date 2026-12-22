# Copyright (c) 2026, NLSIU and contributors
# For license information, please see license.txt

"""The shortlisting committee invitation's "ad is available here" link
opens the uploaded JD (pathways.api.job_opening.open_job_description)
instead of the job posting page, which is closed by the time the committee
meets. Only that link is replaced, so other edits made on the Email Setup
page are kept; a template already changed by hand is left alone. Safe to
run again."""

import re

import frappe

# The "here" link after "the ad, which is available", whatever other
# attributes the editor added (rel="noopener noreferrer", quotes, spacing).
OLD = re.compile(r"""(available\s+<a\s+href=(["']))\{\{\s*posting_link\s*\}\}(\2)""")
NEW = r"\1{{ jd_view_link }}\3"
TEMPLATE = "Shortlisting Committee Invitation"


def execute():
	from pathways.utils.email_events import ensure_email_events

	# Refreshes the rule's variable list (adds jd_view_link); never
	# overwrites staff edits.
	ensure_email_events()

	if not frappe.db.exists("Email Template", TEMPLATE):
		return
	doc = frappe.get_doc("Email Template", TEMPLATE)
	changed = False
	for field in ("response", "response_html"):
		value = doc.get(field) or ""
		new_value = OLD.sub(NEW, value)
		if new_value != value:
			doc.set(field, new_value)
			changed = True
	if changed:
		doc.save(ignore_permissions=True)
