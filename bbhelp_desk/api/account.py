"""Account endpoints for the /bbhelp app: change password, forgot-password options, MD reset.

Passwords are Frappe's own (same as the ERP). Forgot-password emails use Frappe's standard
``frappe.core.doctype.user.user.reset_password`` (called directly by the app), which only
works once an outgoing email account is configured on the site.
"""

import secrets

import frappe
from frappe import _
from frappe.core.doctype.user.user import test_password_strength
from frappe.rate_limiter import rate_limit
from frappe.utils.password import check_password
from frappe.utils.password import update_password as set_password

from bbhelp_desk import permissions
from bbhelp_desk.constants import HELPDESK_ROLES
from bbhelp_desk.utils import named_users

MAX_PASSWORD = 100
# no look-alike characters (0/O, 1/l/I), so a temporary password is easy to read out and type
_ALPHABET = "abcdefghjkmnpqrstuvwxyzABCDEFGHJKMNPQRSTUVWXYZ23456789"


def _check_strength(user: str, password: str):
	if len(password) > MAX_PASSWORD:
		frappe.throw(_("That password is too long."))
	if len(password) < 8:
		frappe.throw(_("Use at least 8 characters."))
	user_data = frappe.db.get_value("User", user, ["first_name", "middle_name", "last_name", "email", "birth_date"])
	result = test_password_strength(password, user_data=user_data) or {}
	feedback = result.get("feedback") or {}
	if feedback and not feedback.get("password_policy_validation_passed", False):
		tips = " ".join(filter(None, [feedback.get("warning"), *(feedback.get("suggestions") or [])]))
		frappe.throw(_("That password is too easy to guess.") + (f" {tips}" if tips else ""))


@frappe.whitelist(allow_guest=True, methods=["GET"])
def reset_options() -> dict:
	"""Whether forgot-password emails can be sent (no account details are revealed)."""
	has_mail = bool(
		frappe.db.exists("Email Account", {"enable_outgoing": 1, "default_outgoing": 1})
		or frappe.conf.get("mail_server")
	)
	return {"email": has_mail}


@frappe.whitelist(methods=["POST"])
@rate_limit(limit=5, seconds=15 * 60)
def change_password(old_password: str, new_password: str) -> dict:
	"""Change the signed-in user's password. Other devices are signed out; this one stays in."""
	user = frappe.session.user
	if user == "Guest":
		raise frappe.PermissionError
	try:
		check_password(user, old_password or "")
	except frappe.AuthenticationError:
		frappe.clear_messages()
		frappe.throw(_("Your current password is not correct."), frappe.AuthenticationError)
	if new_password == old_password:
		frappe.throw(_("Choose a password different from your current one."))
	_check_strength(user, new_password or "")

	set_password(user, new_password, logout_all_sessions=True)  # keeps the current session
	frappe.db.set_value("User", user, "last_password_reset_date", frappe.utils.today())
	return {"ok": True}


# ---------------------------------------------------------------------------- MD: reset for staff
def _require_md():
	if not permissions.is_md():
		frappe.throw(_("Only the MD can reset passwords."), frappe.PermissionError)


def _resettable_users() -> list[dict]:
	"""Helpdesk users the MD may reset: never Administrator, System Managers or the MD themself."""
	me = frappe.session.user
	users = set(
		frappe.get_all("Has Role", filters={"role": ["in", HELPDESK_ROLES], "parenttype": "User"}, pluck="parent")
	)
	admins = set(
		frappe.get_all("Has Role", filters={"role": "System Manager", "parenttype": "User"}, pluck="parent")
	)
	users -= admins | {"Administrator", "Guest", me}
	if not users:
		return []
	return named_users(users)


@frappe.whitelist(methods=["GET"])
def resettable_users() -> list[dict]:
	_require_md()
	return _resettable_users()


@frappe.whitelist(methods=["POST"])
@rate_limit(limit=20, seconds=60 * 60)
def reset_user_password(user: str) -> dict:
	"""Give a staff member a temporary password (shown once to the MD) and sign them out everywhere."""
	_require_md()
	if user not in {u.user for u in _resettable_users()}:
		frappe.throw(_("You can't reset this person's password here."), frappe.PermissionError)

	temp = "-".join("".join(secrets.choice(_ALPHABET) for _ in range(4)) for _ in range(3))
	set_password(user, temp, logout_all_sessions=True)  # signs that person out on every device
	frappe.get_doc(
		{
			"doctype": "Activity Log",
			"subject": _("Password reset by {0} from BB Helpdesk").format(frappe.session.user),
			"reference_doctype": "User",
			"reference_name": user,
			"user": frappe.session.user,
			"status": "Success",
		}
	).insert(ignore_permissions=True)
	return {"user": user, "temporary_password": temp}
