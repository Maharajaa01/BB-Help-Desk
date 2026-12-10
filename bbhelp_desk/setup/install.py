"""Install / migrate setup: roles and default settings. Safe to run repeatedly."""

import frappe

from bbhelp_desk.constants import ROLE_MANAGER, ROLE_MD, ROLE_SENIOR_MANAGER, ROLE_STAFF

# Staff only use the /bbhelp app; management may also use desk lists and reports.
ROLES = {
	ROLE_STAFF: {"desk_access": 0},
	ROLE_MANAGER: {"desk_access": 1},
	ROLE_SENIOR_MANAGER: {"desk_access": 1},
	ROLE_MD: {"desk_access": 1},
}

SETTINGS_DEFAULTS = {
	"urgent_ack_minutes": 15,
	"urgent_resolution_hours": 4,
	"normal_resolution_hours": 24,
	"weekly_review_day": "Monday",
}


def after_install():
	setup()


def after_migrate():
	setup()


def setup():
	create_roles()
	set_default_settings()
	set_default_checks()
	create_upload_folder()
	seed_duty_settings()


# Sample leaving timings and posts for street duty, created once; management edits them in the app.
DUTY_SAMPLE_SLOTS = (("Timing 1", "16:00:00"), ("Timing 2", "17:00:00"), ("Timing 3", "18:00:00"), ("Timing 4", "19:00:00"))
DUTY_SAMPLE_POSTS = (("Tuition gate", 0), ("Post 2", 100), ("Post 3", 200), ("Post 4", 300), ("Post 5", 400))


def seed_duty_settings():
	if not frappe.db.exists("DocType", "Duty Settings"):
		return
	if frappe.db.exists("Singles", {"doctype": "Duty Settings", "field": "place_name"}):
		return
	s = frappe.get_doc("Duty Settings")
	s.enabled = 1
	s.place_name = "BB Academy Tuition"
	s.street_name = "Vivekananda Street"
	s.generate_before_minutes = 60
	s.reach_before_minutes = 20
	if not s.slots:
		for label, t in DUTY_SAMPLE_SLOTS:
			s.append("slots", {"slot_label": label, "leave_time": t, "duty_minutes": 30, "is_active": 1})
	if not s.posts:
		for label, m in DUTY_SAMPLE_POSTS:
			s.append("posts", {"post_label": label, "distance_m": m, "is_active": 1})
	s.save(ignore_permissions=True)


def create_upload_folder():
	from bbhelp_desk.services.files import ensure_folder

	ensure_folder()


def create_roles():
	for role_name, props in ROLES.items():
		if frappe.db.exists("Role", role_name):
			continue
		frappe.get_doc({"doctype": "Role", "role_name": role_name, **props}).insert(ignore_permissions=True)


def set_default_settings():
	"""Fill only settings that have never been set, so admin changes survive migrations."""
	for fieldname, value in SETTINGS_DEFAULTS.items():
		if frappe.db.get_single_value("Helpdesk Settings", fieldname) in (None, "", 0):
			frappe.db.set_single_value("Helpdesk Settings", fieldname, value)


# Check fields: a stored 0 is a real choice, so only fill them when never saved.
CHECK_DEFAULTS = {"managers_see_all": 1}


def set_default_checks():
	for fieldname, value in CHECK_DEFAULTS.items():
		if not frappe.db.exists("Singles", {"doctype": "Helpdesk Settings", "field": fieldname}):
			frappe.db.set_single_value("Helpdesk Settings", fieldname, value)


def grant_staff_role_to_employees(dry_run: bool = True) -> list[str]:
	"""Give the Helpdesk Staff role to every enabled user linked to an Active Employee.

	Not run automatically. From the bench directory:
	    bench --site <site> execute bbhelp_desk.setup.install.grant_staff_role_to_employees --kwargs "{'dry_run': False}"
	"""
	users = frappe.get_all(
		"Employee",
		filters={"status": "Active", "user_id": ["is", "set"]},
		pluck="user_id",
	)
	granted = []
	for user in sorted(set(users)):
		if not frappe.db.get_value("User", user, "enabled"):
			continue
		if ROLE_STAFF in frappe.get_roles(user):
			continue
		granted.append(user)
		if not dry_run:
			frappe.get_doc("User", user).add_roles(ROLE_STAFF)
	if not dry_run:
		frappe.db.commit()
	return granted
