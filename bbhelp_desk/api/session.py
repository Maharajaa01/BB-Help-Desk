"""Boot data for the /bbhelp app: who the user is, what they may do, and form options."""

import frappe

from bbhelp_desk import permissions
from bbhelp_desk.constants import APP_NAMES, HELPDESK_ROLES, VOICE_MAX_SECONDS
from bbhelp_desk.services import projects
from bbhelp_desk.services.files import MAX_BYTES, PHOTO
from bbhelp_desk.services.issues import COMMENT_MAX_PHOTOS, ISSUE_MAX_PHOTOS
from bbhelp_desk.utils import employee_for_user, full_name


@frappe.whitelist(methods=["GET"])
def get_boot() -> dict:
	user = frappe.session.user
	if user == "Guest":
		raise frappe.PermissionError
	ctx = permissions.get_context(user)
	has_access = ctx.is_admin or bool(ctx.roles.intersection(HELPDESK_ROLES))

	boot = {
		"user": user,
		"full_name": full_name(user),
		"has_access": has_access,
		"roles": {
			"staff": True,
			"manager": ctx.is_manager,
			"senior_manager": ctx.is_senior,
			"md": ctx.is_md or ctx.is_admin,
			"management": permissions.is_management(user),
			# handles app issues / feature requests ("Report App Issue")
			"developer": ctx.is_developer,
		},
	}
	if not has_access:
		return boot

	emp = employee_for_user(user)
	boot["employee"] = (
		{"name": emp.name, "employee_name": emp.employee_name, "department": emp.department, "designation": emp.designation}
		if emp
		else None
	)
	boot["options"] = {
		"departments": frappe.get_all(
			"Department", filters={"is_group": 0, "disabled": 0}, pluck="name", order_by="name asc"
		),
		"classes": frappe.get_all(
			"Helpdesk Class", filters={"is_active": 1}, pluck="name", order_by="class_name asc"
		),
		# active projects an issue / idea / task can (optionally) be mapped to
		"projects": projects.options(),
		"apps": list(APP_NAMES),
	}
	from bbhelp_desk.services import announcements, notify

	boot["unread_notifications"] = notify.unread_count()
	boot["pending_announcements"] = announcements.pending_critical()
	boot["settings"] = {"allow_self_vote": bool(frappe.db.get_single_value("Helpdesk Settings", "allow_self_vote"))}
	from bbhelp_desk.services import push

	boot["push"] = push.public_config()
	from bbhelp_desk.services import duty

	# the Duty screen is shown only to mapped employees and management
	boot["duty"] = duty.access(user)
	boot["limits"] = {
		"voice_max_seconds": VOICE_MAX_SECONDS,
		"announcement_audio_max_seconds": announcements.AUDIO_MAX_SECONDS,
		"issue_max_photos": ISSUE_MAX_PHOTOS,
		"comment_max_photos": COMMENT_MAX_PHOTOS,
		"photo_max_mb": MAX_BYTES[PHOTO] // (1024 * 1024),
	}
	return boot
