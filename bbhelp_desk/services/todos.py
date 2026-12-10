"""Personal to-do list, stored in Frappe's standard ToDo DocType (so it also shows in the desk).

Rules (enforced here, with explicit user filters, because System Managers can read every
ToDo on the site through Frappe's own rules):

* everyone sees to-dos allocated to them, plus those they gave to someone else;
* anyone can add a to-do for themselves; only management can give one to another person,
  and only to someone with a helpdesk role. The MD can give to-dos to everyone; managers and
  senior managers to everyone except the MD;
* a linked issue must be readable by the creator, and an MD Only issue can only be linked on a
  to-do for an MD; the issue link is hidden from anyone who cannot read the issue;
* the assignee or the creator can tick a to-do off; only the creator can remove it.
"""

import html
import re

import frappe
from frappe import _
from frappe.utils import escape_html, getdate, strip_html_tags

from bbhelp_desk import permissions
from bbhelp_desk.constants import HELPDESK_ROLES, ISSUE, ROLE_MD, Visibility
from bbhelp_desk.utils import full_name, named_users

PRIORITIES = ("High", "Medium", "Low")
MAX_TEXT = 1000
MAX_BULK = 50
FIELDS = [
	"name",
	"description",
	"status",
	"priority",
	"date",
	"reference_type",
	"reference_name",
	"allocated_to",
	"assigned_by",
	"owner",
	"creation",
]


def _helpdesk_users() -> set[str]:
	return set(
		frappe.get_all(
			"Has Role", filters={"role": ["in", HELPDESK_ROLES], "parenttype": "User"}, pluck="parent"
		)
	)


def _md_users() -> set[str]:
	return set(frappe.get_all("Has Role", filters={"role": ROLE_MD, "parenttype": "User"}, pluck="parent"))


def _givable_users(user: str) -> set[str]:
	"""People ``user`` may give a to-do to: the MD reaches everyone, other managers all but the MD."""
	users = _helpdesk_users() - {"Administrator", "Guest"}
	if not permissions.is_md(user):
		users -= _md_users()
	return users


def people() -> list[dict]:
	"""People a manager can give a to-do to (names only, no contact details)."""
	if not permissions.is_management():
		frappe.throw(_("Only the management team can give to-dos to others."), frappe.PermissionError)
	users = _givable_users(frappe.session.user)
	if not users:
		return []
	return named_users(users)


def _plain(description) -> str:
	"""ToDo descriptions are HTML; the app shows plain text (rendered as text, never as HTML)."""
	text = re.sub(r"<br\s*/?>|</p>", "\n", description or "", flags=re.I)
	return html.unescape(strip_html_tags(text)).strip()


def _row(t, user: str) -> dict:
	issue = None
	if t.reference_type == ISSUE and t.reference_name:
		ref = permissions._load_issue(t.reference_name)
		if ref and permissions.can_read_issue(ref, user):
			issue = t.reference_name
	return {
		"name": t.name,
		"text": _plain(t.description),
		"status": t.status,
		"priority": t.priority,
		"date": t.date,
		"issue": issue,
		# other ERP assignments (e.g. a Leave Application) are shown by type only
		"reference_type": t.reference_type if t.reference_type and t.reference_type != ISSUE else None,
		"allocated_to": {"user": t.allocated_to, "name": full_name(t.allocated_to)},
		"assigned_by": {"user": t.assigned_by, "name": full_name(t.assigned_by)} if t.assigned_by else None,
		"mine": t.allocated_to == user,
		"can_remove": user in (t.assigned_by, t.owner),
		"creation": t.creation,
	}


def list_todos(scope: str = "mine", status: str = "Open") -> dict:
	user = frappe.session.user
	filters = [["status", "=", "Closed" if status == "Closed" else "Open"]]
	if scope == "given":
		filters += [["assigned_by", "=", user], ["allocated_to", "!=", user]]
	elif scope == "mine":
		filters.append(["allocated_to", "=", user])
	else:
		frappe.throw(_("Unknown list."))

	rows = frappe.get_all(
		"ToDo",
		filters=filters,
		fields=FIELDS,
		order_by="date is null, date asc, creation desc" if status != "Closed" else "modified desc",
		limit_page_length=200,
	)
	counts = {
		"mine": frappe.db.count("ToDo", {"status": "Open", "allocated_to": user}),
		"given": frappe.db.count(
			"ToDo", {"status": "Open", "assigned_by": user, "allocated_to": ["!=", user]}
		),
	}
	return {"rows": [_row(t, user) for t in rows], "counts": counts}


def _clean_text(text) -> str:
	text = (text or "").strip() if isinstance(text, str) else ""
	if not text:
		frappe.throw(_("Write what needs to be done."))
	if len(text) > MAX_TEXT:
		frappe.throw(_("Please keep it under {0} characters.").format(MAX_TEXT))
	return text


def _check_allocated(user: str, allocated_to: str):
	if allocated_to == user:
		return
	if not permissions.is_management(user):
		frappe.throw(_("Only the management team can give to-dos to others."), frappe.PermissionError)
	if allocated_to not in _helpdesk_users() or not frappe.db.get_value("User", allocated_to, "enabled"):
		frappe.throw(_("This person doesn't use the helpdesk."))
	if allocated_to not in _givable_users(user):
		frappe.throw(_("Only the MD can give to-dos to the MD."), frappe.PermissionError)


def _insert(text: str, user: str, allocated_to: str, date, priority: str, issue: str | None):
	doc = frappe.get_doc(
		{
			"doctype": "ToDo",
			"status": "Open",
			"priority": priority,
			"date": getdate(date) if date else None,
			# the ToDo field is HTML (Text Editor) in the desk: store escaped text
			"description": escape_html(text).replace("\n", "<br>"),
			"allocated_to": allocated_to,
			"assigned_by": user,
			"reference_type": ISSUE if issue else None,
			"reference_name": issue or None,
		}
	)
	doc.insert(ignore_permissions=True)
	if not date and doc.date:
		# ToDo's "date" defaults to Today in Frappe; an undated to-do must stay undated
		frappe.db.set_value("ToDo", doc.name, "date", None, update_modified=False)
		doc.date = None
	return doc


def add_todo(text: str, date=None, priority: str = "Medium", allocated_to: str | None = None, issue: str | None = None) -> dict:
	user = frappe.session.user
	text = _clean_text(text)
	if priority not in PRIORITIES:
		priority = "Medium"

	allocated_to = allocated_to or user
	_check_allocated(user, allocated_to)

	if issue:
		ref = permissions._load_issue(issue)
		if not ref or not permissions.can_read_issue(ref, user):
			frappe.throw(_("Issue {0} was not found.").format(issue))
		if ref.visibility == Visibility.MD_ONLY and allocated_to != "Administrator" and ROLE_MD not in frappe.get_roles(allocated_to):
			frappe.throw(_("A confidential issue can only be linked on a to-do for the MD."), frappe.PermissionError)
		if ref.visibility == Visibility.DEVELOPER and not permissions.can_read_issue(ref, allocated_to, management_only=True):
			frappe.throw(_("This issue can only be linked on a to-do for the MD or a Software Developer."), frappe.PermissionError)

	return _row(_insert(text, user, allocated_to, date, priority, issue), user)


def add_todos(texts, date=None, priority: str = "Medium", allocated_to: str | None = None) -> dict:
	"""Several to-dos at once (pasted as a list). All or nothing."""
	user = frappe.session.user
	if isinstance(texts, str):
		texts = frappe.parse_json(texts)
	if not isinstance(texts, list) or not texts:
		frappe.throw(_("Write what needs to be done."))
	if len(texts) > MAX_BULK:
		frappe.throw(_("Please add at most {0} to-dos at a time.").format(MAX_BULK))
	texts = [_clean_text(t) for t in texts]
	if priority not in PRIORITIES:
		priority = "Medium"
	allocated_to = allocated_to or user
	_check_allocated(user, allocated_to)
	return {"rows": [_row(_insert(t, user, allocated_to, date, priority, None), user) for t in texts]}


def _load_own(name: str):
	"""A to-do the current user is allocated or created; anything else looks missing."""
	user = frappe.session.user
	t = frappe.db.get_value("ToDo", name, FIELDS, as_dict=True)
	if not t or user not in (t.allocated_to, t.assigned_by, t.owner) or t.status == "Cancelled":
		frappe.throw(_("To-do not found."), frappe.DoesNotExistError)
	return t


def set_done(name: str, done: int) -> dict:
	_load_own(name)
	doc = frappe.get_doc("ToDo", name)
	doc.status = "Closed" if int(done or 0) else "Open"
	doc.save(ignore_permissions=True)
	return {"status": doc.status}


def remove(name: str) -> dict:
	t = _load_own(name)
	if frappe.session.user not in (t.assigned_by, t.owner):
		frappe.throw(_("Only the person who added this to-do can remove it."), frappe.PermissionError)
	doc = frappe.get_doc("ToDo", name)
	doc.status = "Cancelled"
	doc.save(ignore_permissions=True)
	return {"status": doc.status}
