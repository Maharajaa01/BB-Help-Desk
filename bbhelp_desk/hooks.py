app_name = "bbhelp_desk"
app_title = "BB Help Desk"
app_publisher = "Maharaja"
app_description = "This App this Used for the Staff Help Desk Ticket Management "
app_email = "vijaymaharajan38@gmail.com"
app_license = "mit"

# Apps
# ------------------

# required_apps = []

# Each item in the list will be shown as an app in the apps page
# add_to_apps_screen = [
# 	{
# 		"name": "bbhelp_desk",
# 		"logo": "/assets/bbhelp_desk/logo.png",
# 		"title": "BB Help Desk",
# 		"route": "/bbhelp_desk",
# 		"has_permission": "bbhelp_desk.api.permission.has_app_permission"
# 	}
# ]

# Includes in <head>
# ------------------

# include js, css files in header of desk.html
# app_include_css = "/assets/bbhelp_desk/css/bbhelp_desk.css"
# app_include_js = "/assets/bbhelp_desk/js/bbhelp_desk.js"

# include js, css files in header of web template
# web_include_css = "/assets/bbhelp_desk/css/bbhelp_desk.css"
# web_include_js = "/assets/bbhelp_desk/js/bbhelp_desk.js"

# include custom scss in every website theme (without file extension ".scss")
# website_theme_scss = "bbhelp_desk/public/scss/website"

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
# app_include_icons = "bbhelp_desk/public/icons.svg"

# Home Pages
# ----------

# application home page (will override Website Settings)
# home_page = "login"

# website user home page (by Role)
# role_home_page = {
# 	"Role": "home_page"
# }

# Generators
# ----------

# automatically create page for each record of this doctype
# website_generators = ["Web Page"]

# Jinja
# ----------

# add methods and filters to jinja environment
# jinja = {
# 	"methods": "bbhelp_desk.utils.jinja_methods",
# 	"filters": "bbhelp_desk.utils.jinja_filters"
# }

# Installation
# ------------

# before_install = "bbhelp_desk.install.before_install"
# after_install = "bbhelp_desk.install.after_install"

# Uninstallation
# ------------

# before_uninstall = "bbhelp_desk.uninstall.before_uninstall"
# after_uninstall = "bbhelp_desk.uninstall.after_uninstall"

# Integration Setup
# ------------------
# To set up dependencies/integrations with other apps
# Name of the app being installed is passed as an argument

# before_app_install = "bbhelp_desk.utils.before_app_install"
# after_app_install = "bbhelp_desk.utils.after_app_install"

# Integration Cleanup
# -------------------
# To clean up dependencies/integrations with other apps
# Name of the app being uninstalled is passed as an argument

# before_app_uninstall = "bbhelp_desk.utils.before_app_uninstall"
# after_app_uninstall = "bbhelp_desk.utils.after_app_uninstall"

# Desk Notifications
# ------------------
# See frappe.core.notifications.get_notification_config

# notification_config = "bbhelp_desk.notifications.get_notification_config"

# Permissions
# -----------
# Permissions evaluated in scripted ways

# permission_query_conditions = {
# 	"Event": "frappe.desk.doctype.event.event.get_permission_query_conditions",
# }
#
# has_permission = {
# 	"Event": "frappe.desk.doctype.event.event.has_permission",
# }

# DocType Class
# ---------------
# Override standard doctype classes

# override_doctype_class = {
# 	"ToDo": "custom_app.overrides.CustomToDo"
# }

# Document Events
# ---------------
# Hook on document methods and events

# doc_events = {
# 	"*": {
# 		"on_update": "method",
# 		"on_cancel": "method",
# 		"on_trash": "method"
# 	}
# }

# Scheduled Tasks
# ---------------

# scheduler_events = {
# 	"all": [
# 		"bbhelp_desk.tasks.all"
# 	],
# 	"daily": [
# 		"bbhelp_desk.tasks.daily"
# 	],
# 	"hourly": [
# 		"bbhelp_desk.tasks.hourly"
# 	],
# 	"weekly": [
# 		"bbhelp_desk.tasks.weekly"
# 	],
# 	"monthly": [
# 		"bbhelp_desk.tasks.monthly"
# 	],
# }

# Testing
# -------

# before_tests = "bbhelp_desk.install.before_tests"

# Overriding Methods
# ------------------------------
#
# override_whitelisted_methods = {
# 	"frappe.desk.doctype.event.event.get_events": "bbhelp_desk.event.get_events"
# }
#
# each overriding function accepts a `data` argument;
# generated from the base implementation of the doctype dashboard,
# along with any modifications made in other Frappe apps
# override_doctype_dashboards = {
# 	"Task": "bbhelp_desk.task.get_dashboard_data"
# }

# exempt linked doctypes from being automatically cancelled
#
# auto_cancel_exempted_doctypes = ["Auto Repeat"]

# Ignore links to specified DocTypes when deleting documents
# -----------------------------------------------------------

# ignore_links_on_delete = ["Communication", "ToDo"]

# Request Events
# ----------------
# before_request = ["bbhelp_desk.utils.before_request"]
# after_request = ["bbhelp_desk.utils.after_request"]

# Job Events
# ----------
# before_job = ["bbhelp_desk.utils.before_job"]
# after_job = ["bbhelp_desk.utils.after_job"]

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
# 	"bbhelp_desk.auth.validate"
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



# ---------------------------------------------------------------------------------------------
# BB Help Desk
# ---------------------------------------------------------------------------------------------

after_install = "bbhelp_desk.setup.install.after_install"
after_migrate = "bbhelp_desk.setup.install.after_migrate"

# Record-level access. Every rule lives in bbhelp_desk/permissions.py; see its docstring.
_P = "bbhelp_desk.permissions"

permission_query_conditions = {
	"Helpdesk Issue": f"{_P}.get_issue_conditions",
	"Helpdesk Comment": f"{_P}.get_comment_conditions",
	"Helpdesk Status History": f"{_P}.get_status_history_conditions",
	"Helpdesk Assignment": f"{_P}.get_assignment_conditions",
	"Helpdesk Feedback": f"{_P}.get_feedback_conditions",
	"Helpdesk Notification": f"{_P}.get_notification_conditions",
	"MD Task": f"{_P}.get_md_task_conditions",
	"Shift Handover": f"{_P}.get_shift_handover_conditions",
	# child tables: Frappe checks only the parent's role permission for direct child queries
	"Helpdesk Attachment": f"{_P}.get_attachment_conditions",
	"Shift Handover Issue": f"{_P}.get_handover_issue_conditions",
	# Frappe lists files attached to any role-readable DocType; restrict helpdesk attachments
	"File": f"{_P}.get_file_conditions",
}

has_permission = {
	"Helpdesk Issue": f"{_P}.has_issue_permission",
	"Helpdesk Comment": f"{_P}.has_comment_permission",
	"Helpdesk Status History": f"{_P}.has_issue_log_permission",
	"Helpdesk Assignment": f"{_P}.has_issue_log_permission",
	"Helpdesk Feedback": f"{_P}.has_issue_log_permission",
	"Helpdesk Notification": f"{_P}.has_notification_permission",
	"MD Task": f"{_P}.has_md_task_permission",
	"Shift Handover": f"{_P}.has_shift_handover_permission",
}

# Link-field search must not bypass record rules (see permissions.search_issues).
standard_queries = {
	"Helpdesk Issue": f"{_P}.search_issues",
}

# /bbhelp Vue app (built by frontend/, page generated into www/bbhelp.html)
after_request = ["bbhelp_desk.http.after_request"]

website_route_rules = [
	{"from_route": "/bbhelp/<path:app_path>", "to_route": "bbhelp"},
]

scheduler_events = {
	"daily": [
		"bbhelp_desk.services.files.cleanup_staged_files",
	],
	"cron": {
		# announcements: notify when the publish time arrives, expire past the expiry date
		"*/5 * * * *": [
			"bbhelp_desk.services.announcements.run_schedule",
			# street duty: allocate each leaving time shortly before it
			"bbhelp_desk.services.duty.run_schedule",
		],
	},
}
