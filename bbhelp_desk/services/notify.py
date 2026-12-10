"""In-app notifications through Frappe's Notification Log (the desk bell + the app's inbox).

* ``type="Alert"`` never sends email (the site has no outgoing mail server).
* Every delivery is recorded in Helpdesk Notification under a ``dedup_key``; the same key is
  never delivered twice to the same person, even if an action is retried.
* Subjects must not contain anything the recipient may not see (callers pass safe text).
* The same subject also goes to the recipients' phones as a push (services/push.py) when
  OneSignal is configured; it is queued after the transaction commits.
"""

import frappe
from frappe.utils import now_datetime

APP = "/bbhelp"

DOC_LINKS = {
	"Helpdesk Issue": "/issues/{}",
	"Staff Suggestion": "/suggestions/{}",
	"Staff Announcement": "/announcements/{}",
	"Staff Task": "/tasks?task={}",
	"Duty Roster": "/duty?roster={}",
	"Duty Round Plan": "/duty",
}


def app_link(doctype: str, name: str) -> str:
	return APP + DOC_LINKS.get(doctype, "/").format(name)


def notify(recipients, subject: str, doctype: str, name: str, event: str, key: str, from_user: str | None = None):
	"""Notify each recipient once per ``key``. The acting user is never notified about their own action."""
	actor = from_user or frappe.session.user
	delivered = []
	for user in sorted({r for r in recipients or [] if r and r not in ("Guest", "Administrator", actor)}):
		dedup_key = f"{key}:{user}"[:140]
		if frappe.db.exists("Helpdesk Notification", {"dedup_key": dedup_key}):
			continue
		frappe.get_doc(
			{
				"doctype": "Helpdesk Notification",
				"dedup_key": dedup_key,
				"event": event,
				"reference_doctype": doctype,
				"reference_name": name,
				"recipient": user,
				"sent_on": now_datetime(),
			}
		).insert(ignore_permissions=True)
		frappe.get_doc(
			{
				"doctype": "Notification Log",
				"for_user": user,
				"from_user": actor if actor not in ("Guest",) else None,
				"type": "Alert",
				"subject": subject,
				"document_type": doctype,
				"document_name": name,
				"link": app_link(doctype, name),
			}
		).insert(ignore_permissions=True)
		delivered.append(user)
	if delivered:
		from bbhelp_desk.services import push

		push.send(delivered, subject, app_link(doctype, name), topic=f"{doctype}:{name}", key=key)
	return len(delivered)


def management_users(doc=None) -> list[str]:
	"""Enabled management users; with an issue ``doc``, only those who may handle it."""
	from bbhelp_desk import permissions
	from bbhelp_desk.constants import MANAGEMENT_ROLES, Visibility

	users = set(
		frappe.get_all("Has Role", filters={"role": ["in", MANAGEMENT_ROLES], "parenttype": "User"}, pluck="parent")
	)
	if doc is not None and doc.get("visibility") == Visibility.DEVELOPER:
		users |= permissions.developer_users()
	if not users:
		return []
	users = frappe.get_all(
		"User",
		filters=[["name", "in", list(users)], ["name", "not in", ("Administrator", "Guest")], ["enabled", "=", 1]],
		pluck="name",
	)
	if doc is None:
		return users
	return [u for u in users if permissions.can_read_issue(doc, u, management_only=True)]


# ---------------------------------------------------------------------------- inbox
APP_DOCTYPES = tuple(DOC_LINKS)


def inbox(limit: int = 30) -> dict:
	user = frappe.session.user
	filters = {"for_user": user, "document_type": ["in", APP_DOCTYPES]}
	rows = frappe.get_all(
		"Notification Log",
		filters=filters,
		fields=["name", "subject", "document_type", "document_name", "read", "creation", "from_user"],
		order_by="creation desc",
		limit_page_length=min(max(int(limit or 30), 1), 100),
	)
	for r in rows:
		r["link"] = DOC_LINKS.get(r.document_type, "/").format(r.document_name)
		r["subject"] = frappe.utils.strip_html_tags(r.subject or "")
	return {"rows": rows, "unread": unread_count()}


def unread_count() -> int:
	return frappe.db.count(
		"Notification Log", {"for_user": frappe.session.user, "read": 0, "document_type": ["in", APP_DOCTYPES]}
	)


def mark_read(name: str | None = None) -> dict:
	filters = {"for_user": frappe.session.user, "read": 0, "document_type": ["in", APP_DOCTYPES]}
	if name:
		filters["name"] = name
	for n in frappe.get_all("Notification Log", filters=filters, pluck="name"):
		frappe.db.set_value("Notification Log", n, "read", 1, update_modified=False)
	return {"unread": unread_count()}
