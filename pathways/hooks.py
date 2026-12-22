app_name = "pathways"
app_title = "Pathways"
app_publisher = "NLSIU"
app_description = "NLSIU Recruitment Management"
app_email = "admin@example.com"
app_license = "mit"

# Apps
# ------------------

# required_apps = []

# Each item in the list will be shown as an app in the apps page
add_to_apps_screen = [
	{
		"name": "pathways",
		"logo": "/assets/pathways/images/pathways-logo.svg",
		"title": "Pathways",
		"route": "/pathways",
		"has_permission": "pathways.permissions.has_app_permission",
	}
]

# Desk settings-dropdown entry so staff who land on the Desk (a direct
# bookmark, a shared link, etc.) have a one-click way back into the app
# instead of hunting for the core "Apps" item. Synced into Navbar
# Settings by frappe.core.doctype.navbar_settings on every bench migrate
# — the documented extension point for this, not a one-off fixture.
# Website Users (candidates) never see the Desk navbar at all.

standard_navbar_items = [
	{
		"item_label": "Pathways",
		"item_type": "Route",
		"route": "/pathways",
		"icon": "layout-grid",
		# Set by extend_bootinfo from the configurable Pathways role list.
		"condition": "frappe.boot.pathways_has_access",
		"is_standard": 1,
	}
]

extend_bootinfo = "pathways.permissions.extend_bootinfo"

# Includes in <head>
# ------------------

# include js, css files in header of desk.html
# app_include_css = "/assets/pathways/css/pathways.css"
# app_include_js = "/assets/pathways/js/pathways.js"

# include js, css files in header of web template
# web_include_css = "/assets/pathways/css/pathways.css"
# web_include_js = "/assets/pathways/js/pathways.js"

# include custom scss in every website theme (without file extension ".scss")
# website_theme_scss = "pathways/public/scss/website"

# include js, css files in header of web form
# webform_include_js = {"doctype": "public/js/doctype.js"}
# webform_include_css = {"doctype": "public/css/doctype.css"}

# include js in page
# page_js = {"page" : "public/js/file.js"}

# include js in doctype views
# doctype_js = {"doctype" : "public/js/doctype.js"}
# doctype_list_js = {"doctype" : "public/js/doctype_list.js"}
# doctype_tree_js = {"doctype" : "public/js/doctype_tree.js"}
# doctype_calendar_js = {"doctype" : "public/js/doctype_calendar.js"}

# Svg Icons
# ------------------
# include app icons in desk
# app_include_icons = "pathways/public/icons.svg"

# Website Route Rules
# --------------------
# Serves the Vue SPA for every /pathways/* path from the www/pathways.py
# page, matching the standard Frappe pattern used by CRM/Helpdesk/HRMS.

website_route_rules = [
	{"from_route": "/pathways/<path:app_path>", "to_route": "pathways"},
]

# Public job feeds for Indeed and the NLSIU website: /jobs-feed.xml and
# /jobs-feed.json (pathways.api.public_feed).
# Installable app: /pathways.webmanifest and the /pathways-sw.js service
# worker (pathways.pwa).
page_renderer = ["pathways.api.public_feed.JobFeedPage", "pathways.pwa.PWAPage"]

# Home Pages
# ----------
#
# Every Pathways role lands straight in the SPA at /pathways after
# login — the same single-app pattern used by HRMS/CRM/Helpdesk (Frappe
# auto-skips the /apps tile screen when only one non-framework app is
# installed, see frappe.apps.get_default_path). The SPA's own router
# (pathways/frontend/src/router.js) then routes staff vs. candidate to
# their correct page client-side.
#
# get_website_user_home_page (a function, resolved before the static
# role_home_page dict) is used instead of role_home_page directly:
# frappe.get_roles("Administrator") returns every role in the system,
# so a plain dict lookup could non-deterministically match "Pathways
# Candidate" first and misroute the superuser into the candidate
# portal. pathways.utils.home.get_home_page excludes Administrator
# explicitly and only special-cases the real Candidate role.

get_website_user_home_page = "pathways.utils.home.get_home_page"

# Generators
# ----------

# automatically create page for each record of this doctype
# website_generators = ["Web Page"]

# automatically load and sync documents of this doctype from downstream apps
# importable_doctypes = [doctype_1]

# Jinja
# ----------

# add methods and filters to jinja environment
jinja = {
	# The NLSIU letterhead (pathways.utils.letterhead) reads the logo through this.
	"methods": ["pathways.utils.letterhead.pathways_logo_src", "pathways.utils.letterhead.pathways_letterhead"],
}

# Installation
# ------------

after_install = "pathways.install.after_install"

# Uninstallation
# ------------

# before_uninstall = "pathways.uninstall.before_uninstall"
# after_uninstall = "pathways.uninstall.after_uninstall"

# Integration Setup
# ------------------
# To set up dependencies/integrations with other apps
# Name of the app being installed is passed as an argument

# before_app_install = "pathways.utils.before_app_install"
# after_app_install = "pathways.utils.after_app_install"

# Integration Cleanup
# -------------------
# To clean up dependencies/integrations with other apps
# Name of the app being uninstalled is passed as an argument

# before_app_uninstall = "pathways.utils.before_app_uninstall"
# after_app_uninstall = "pathways.utils.after_app_uninstall"

# Build
# ------------------
# To hook into the build process

# after_build = "pathways.build.after_build"

# Desk Notifications
# ------------------
# See frappe.core.notifications.get_notification_config

# notification_config = "pathways.notifications.get_notification_config"

# Awesome Bar
# -----------
# Extra search results: list of dicts with label, description, route, index.
# route: ["List", "ToDo"], "/desk/docs/some/page", or "https://example.com"
# awesomebar_search = ["pathways.search.awesomebar_results"]

# Permissions
# -----------
# Permissions evaluated in scripted ways

permission_query_conditions = {
	"Application": "pathways.permissions.get_application_permission_query_conditions",
	"Interview": "pathways.permissions.get_interview_permission_query_conditions",
	"Document Collection": "pathways.permissions.get_document_collection_permission_query_conditions",
	"Offer Appointment Order": "pathways.permissions.get_offer_permission_query_conditions",
	"Joining": "pathways.permissions.get_joining_permission_query_conditions",
	"IT Facilities Provisioning Request": "pathways.permissions.get_it_request_permission_query_conditions",
	"Shortlisting Score": "pathways.permissions.get_shortlisting_score_permission_query_conditions",
	"Shortlisting Member Score": "pathways.permissions.get_shortlisting_member_score_permission_query_conditions",
	"Interview Assessment": "pathways.permissions.get_interview_assessment_permission_query_conditions",
	"Job Opening": "pathways.permissions.get_job_opening_permission_query_conditions",
}

has_permission = {
	"Application": "pathways.permissions.has_application_permission",
	"Interview": "pathways.permissions.has_interview_permission",
	"Document Collection": "pathways.permissions.has_document_collection_permission",
	"Offer Appointment Order": "pathways.permissions.has_offer_permission",
	"Joining": "pathways.permissions.has_joining_permission",
	"IT Facilities Provisioning Request": "pathways.permissions.has_it_request_permission",
	"Shortlisting Score": "pathways.permissions.has_shortlisting_score_permission",
	"Shortlisting Member Score": "pathways.permissions.has_shortlisting_member_score_permission",
	"Interview Assessment": "pathways.permissions.has_interview_assessment_permission",
	"Job Opening": "pathways.permissions.has_job_opening_permission",
}

# Document Events
# ---------------
# Hook on document methods and events

# Candidates may log in with a mobile number typed as +91 / with spaces:
# bring it to the stored form before Frappe looks the user up.
before_login = ["pathways.utils.candidate_account.before_login"]
# A candidate who sets a new password from a reset link no longer has to
# replace the temporary one.
on_session_creation = ["pathways.utils.candidate_account.clear_temporary_password_after_reset"]

doc_events = {
	# Master Setup integrity guards — no-ops for DocTypes not in
	# pathways.utils.master_setup's registry / INACTIVE_LINK_GUARDS.
	"*": {
		"validate": "pathways.utils.master_setup.validate",
		"on_trash": "pathways.utils.master_setup.on_trash",
	},
	"Application": {
		"on_update": "pathways.utils.audit.log_application_status_change",
	},
	# Offer accepted -> onboarding (document checklist, draft Joining,
	# onboarding email). Idempotent; see pathways.utils.onboarding.
	"Offer Appointment Order": {
		"on_update": "pathways.utils.onboarding.on_offer_update",
	},
}

# Scheduled Tasks
# ---------------

scheduler_events = {
	"hourly": [
		"pathways.tasks.hourly",
	],
	"daily": [
		"pathways.tasks.daily",
	],
}

# Testing
# -------

# before_tests = "pathways.install.before_tests"

# Extend DocType Class
# ------------------------------
#
# Specify custom mixins to extend the standard doctype controller.
# extend_doctype_class = {
# 	"Task": "pathways.custom.task.CustomTaskMixin"
# }

# Overriding Methods
# ------------------------------
#
# override_whitelisted_methods = {
# 	"frappe.desk.doctype.event.event.get_events": "pathways.event.get_events"
# }
#
# each overriding function accepts a `data` argument;
# generated from the base implementation of the doctype dashboard,
# along with any modifications made in other Frappe apps
# override_doctype_dashboards = {
# 	"Task": "pathways.task.get_dashboard_data"
# }

# exempt linked doctypes from being automatically cancelled
#
# auto_cancel_exempted_doctypes = ["Auto Repeat"]

# Ignore links to specified DocTypes when deleting documents
# -----------------------------------------------------------

# ignore_links_on_delete = ["Communication", "ToDo"]

# Request Events
# ----------------
# Old candidate login links (/login?redirect-to=/pathways/portal/...) go to
# the portal's own login page; see pathways/utils/candidate_login.py.
before_request = ["pathways.utils.candidate_login.redirect_old_login_links"]
# after_request = ["pathways.utils.after_request"]

# Job Events
# ----------
# before_job = ["pathways.utils.before_job"]
# after_job = ["pathways.utils.after_job"]

# User Data Protection
# --------------------

# user_data_fields = [
# 	{
# 		"doctype": "{doctype_1}",
# 		"filter_by": "{filter_by}",
# 		"redact_fields": ["{field_1}", "{field_2}"],
# 		"partial": 1,
# 	},
# 	{
# 		"doctype": "{doctype_2}",
# 		"filter_by": "{filter_by}",
# 		"partial": 1,
# 	},
# 	{
# 		"doctype": "{doctype_3}",
# 		"strict": False,
# 	},
# 	{
# 		"doctype": "{doctype_4}"
# 	}
# ]

# Authentication and authorization
# --------------------------------

# auth_hooks = [
# 	"pathways.auth.validate"
# ]

# Automatically update python controller files with type annotations for this app.
# export_python_type_annotations = True

# default_log_clearing_doctypes = {
# 	"Logging DocType Name": 30  # days to retain logs
# }

# Translation
# ------------
# List of apps whose translatable strings should be excluded from this app's translations.
# ignore_translatable_strings_from = []

