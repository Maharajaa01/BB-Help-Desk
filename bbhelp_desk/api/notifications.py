"""In-app notification inbox (the signed-in person's own notifications only)."""

import frappe

from bbhelp_desk.services import notify
from bbhelp_desk.services.suggestions import require_helpdesk_user


@frappe.whitelist(methods=["GET"])
def inbox(limit: int = 30) -> dict:
	require_helpdesk_user()
	return notify.inbox(limit)


@frappe.whitelist(methods=["POST"])
def mark_read(name: str | None = None) -> dict:
	require_helpdesk_user()
	return notify.mark_read(name)


@frappe.whitelist(methods=["POST"])
def send_test_push() -> dict:
	"""Send a test push to the signed-in person's own devices (5 per 10 minutes)."""
	require_helpdesk_user()
	from bbhelp_desk.services import push

	key = frappe.cache.make_key(f"bbhelp:test-push:{frappe.session.user}")
	count = frappe.cache.incrby(key, 1)
	if count == 1:
		frappe.cache.expire(key, 600)
	if count > 5:
		frappe.throw(frappe._("Please wait a few minutes before sending another test."))
	return push.send_test(frappe.session.user)
