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

