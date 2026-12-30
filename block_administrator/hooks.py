app_name = "block_administrator"
app_title = "Block Administrator"
app_publisher = "Immanuel Raj"
app_description = (
    "Block the built-in Administrator account from logging in to your Frappe site"
)
app_email = "iamimmanuelraj@gmail.com"
app_license = "gpl-3.0"

# Apps
# ------------------

# required_apps = []

# Frappe's apps screen. The icon opens the form that holds the setting.
# It has no route of its own, because Frappe also takes people to that route after some
# logins when this is the only app with an icon. `app_home` only says where the icon leads.
app_home = "/desk/system-settings"
add_to_apps_screen = [
    {
        "name": "block_administrator",
        "logo": "/assets/block_administrator/logo.svg",
        "title": "Block Administrator",
        "has_permission": "block_administrator.permissions.has_app_permission",
    }
]

# Includes in <head>
# ------------------

# include js, css files in header of desk.html
# app_include_css = "/assets/block_administrator/css/block_administrator.css"
# app_include_js = "/assets/block_administrator/js/block_administrator.js"

# include js, css files in header of web template
# web_include_css = "/assets/block_administrator/css/block_administrator.css"
# web_include_js = "/assets/block_administrator/js/block_administrator.js"

# include custom scss in every website theme (without file extension ".scss")
# website_theme_scss = "block_administrator/public/scss/website"

# include js, css files in header of web form
# webform_include_js = {"doctype": "public/js/doctype.js"}
# webform_include_css = {"doctype": "public/css/doctype.css"}

# include js in page
# page_js = {"page" : "public/js/file.js"}

# include js in doctype views
# doctype_list_js = {"doctype" : "public/js/doctype_list.js"}
# doctype_tree_js = {"doctype" : "public/js/doctype_tree.js"}
# doctype_calendar_js = {"doctype" : "public/js/doctype_calendar.js"}

# Svg Icons
# ------------------
# include app icons in desk
# app_include_icons = "block_administrator/public/icons.svg"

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
# 	"methods": "block_administrator.utils.jinja_methods",
# 	"filters": "block_administrator.utils.jinja_filters"
# }

# Installation
# ------------

# before_install = "block_administrator.install.before_install"
after_install = "block_administrator.install.after_install"

# Puts the setting back, keeps its text current, and turns off an unsafe block.
after_migrate = "block_administrator.install.after_install"

# Uninstallation
# ------------

before_uninstall = "block_administrator.install.before_uninstall"
# after_uninstall = "block_administrator.uninstall.after_uninstall"

# Integration Setup
# ------------------
# To set up dependencies/integrations with other apps
# Name of the app being installed is passed as an argument

# before_app_install = "block_administrator.utils.before_app_install"
# after_app_install = "block_administrator.utils.after_app_install"

# Integration Cleanup
# -------------------
# To clean up dependencies/integrations with other apps
# Name of the app being uninstalled is passed as an argument

# before_app_uninstall = "block_administrator.utils.before_app_uninstall"
# after_app_uninstall = "block_administrator.utils.after_app_uninstall"

# Desk Notifications
# ------------------
# See frappe.core.notifications.get_notification_config

# notification_config = "block_administrator.notifications.get_notification_config"

# Permissions
# -----------
# Permissions evaluated in scripted ways

# permission_query_conditions = {
# 	"Event": "frappe.desk.doctype.event.event.get_permission_query_conditions",
# }
#
has_permission = {
    "User": "block_administrator.permissions.check_user_permission",
}

# DocType Class
# ---------------
# Override standard doctype classes

# override_doctype_class = {
# 	"ToDo": "custom_app.overrides.CustomToDo"
# }

# Document Events
# ---------------
# Hook on document methods and events

doc_events = {
    "System Settings": {
        "validate": "block_administrator.validations.validate_system_settings",
    },
    # Every doctype, because any table of roles can take a role from a user.
    "*": {
        "before_validate": "block_administrator.validations.check_disabling",
        "validate": "block_administrator.validations.note_change",
        "on_update": "block_administrator.validations.require_system_manager",
        # The same for a submitted document, which runs other events.
        "before_update_after_submit": "block_administrator.validations.note_change",
        "on_update_after_submit": "block_administrator.validations.require_system_manager",
        "before_cancel": "block_administrator.validations.note_change",
        "on_cancel": "block_administrator.validations.require_system_manager",
    },
    "User": {
        "before_rename": "block_administrator.validations.check_merge",
        "on_trash": "block_administrator.validations.note_deletion",
        "after_delete": "block_administrator.validations.require_system_manager",
    },
    "Has Role": {
        "on_trash": "block_administrator.validations.note_deletion",
        "after_delete": "block_administrator.validations.require_system_manager",
    },
}

# Scheduled Tasks
# ---------------

# scheduler_events = {
# 	"all": [
# 		"block_administrator.tasks.all"
# 	],
# 	"daily": [
# 		"block_administrator.tasks.daily"
# 	],
# 	"hourly": [
# 		"block_administrator.tasks.hourly"
# 	],
# 	"weekly": [
# 		"block_administrator.tasks.weekly"
# 	],
# 	"monthly": [
# 		"block_administrator.tasks.monthly"
# 	],
# }

# Testing
# -------

# before_tests = "block_administrator.install.before_tests"

# Overriding Methods
# ------------------------------
#
# override_whitelisted_methods = {
# 	"frappe.desk.doctype.event.event.get_events": "block_administrator.event.get_events"
# }
#
# each overriding function accepts a `data` argument;
# generated from the base implementation of the doctype dashboard,
# along with any modifications made in other Frappe apps
# override_doctype_dashboards = {
# 	"Task": "block_administrator.task.get_dashboard_data"
# }

# exempt linked doctypes from being automatically cancelled
#
# auto_cancel_exempted_doctypes = ["Auto Repeat"]

# Ignore links to specified DocTypes when deleting documents
# -----------------------------------------------------------

# ignore_links_on_delete = ["Communication", "ToDo"]

# Request Events
# ----------------
# before_request = ["block_administrator.utils.before_request"]
# after_request = ["block_administrator.utils.after_request"]

# Job Events
# ----------
# before_job = ["block_administrator.utils.before_job"]
# after_job = ["block_administrator.utils.after_job"]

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

# Runs at the start of a password login, before the password is checked.
before_login = "block_administrator.auth.reject_password_login"

# Runs for every login method before the session is created, so a blocked login
# fails cleanly without leaving a session behind.
on_login = "block_administrator.auth.validate_login"

# Automatically update python controller files with type annotations for this app.
# export_python_type_annotations = True

# default_log_clearing_doctypes = {
# 	"Logging DocType Name": 30  # days to retain logs
# }
