# Copyright (c) 2026, NLSIU and contributors
# For license information, please see license.txt

"""Old candidate links into the site's /login.

Candidates sign in on the portal's own page (/pathways/portal/login): on a
site shared with SLCM, /login is SLCM's page and refuses candidate accounts.
Login emails sent before that change link to
/login?redirect-to=/pathways/portal/..., so a signed-out visit to /login that
is headed for the candidate portal is sent to the portal's login instead.
Nothing else on /login changes."""

from urllib.parse import quote

import frappe
from werkzeug.exceptions import abort
from werkzeug.utils import redirect

PORTAL_PREFIX = "/pathways/portal"
CANDIDATE_LOGIN = PORTAL_PREFIX + "/login"


def candidate_login_target(path, method, user, args):
	"""The portal login URL for this request, or None to leave it alone."""
	if method != "GET" or user != "Guest" or (path or "").rstrip("/") != "/login":
		return None
	target = args.get("redirect-to") or args.get("redirect_to") or ""
	if not (target == PORTAL_PREFIX or target.startswith(PORTAL_PREFIX + "/")) or "//" in target:
		return None
	next_path = target[len("/pathways") :]
	if next_path.startswith("/portal/login") or next_path == "/portal":
		next_path = "/portal/applications"
	return f"{CANDIDATE_LOGIN}?next={quote(next_path, safe='')}"


def redirect_old_login_links():
	"""before_request hook."""
	request = getattr(frappe.local, "request", None)
	if not request:
		return
	url = candidate_login_target(request.path, request.method, frappe.session.user, request.args)
	if url:
		abort(redirect(url, 302))
