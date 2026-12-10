"""Record-level access rules for every bbhelp_desk DocType.

Two mirrors of the same rules live here:

* ``*_condition(user)`` return SQL used by ``permission_query_conditions`` (lists, reports,
  get_list/get_count, group-by counts, link validation).
* ``has_*_permission(doc, ptype, user)`` are ``has_permission`` hooks used for single-document
  access (form load, get_doc, private file downloads via ``File.has_permission``).

Both must stay in sync; tests/test_permissions.py checks them against each other.

Issue visibility
----------------
* MD (and Administrator): everything, including "MD Only" issues.
* Software Developers (Employee designation): "Software Developer" issues, which only the MD
  can raise. They handle them like a manager (accept, close, internal remarks).
* Everyone: issues they raised themselves.
* Senior Manager: every "Management Team" issue.
* Manager: every "Management Team" issue when Helpdesk Settings > "Managers see every team
  issue" is on (the default). When it is off: issues assigned to / accepted by them, plus
  issues of the departments listed for them in Helpdesk Settings > Manager Scope.
* Staff: "Management Team" issues a manager assigned to them, while they stay assigned. They
  handle it like a manager (internal remarks, accept, close) but cannot re-assign it.

"MD Only" issues are therefore never reachable by a manager or senior manager unless they
reported it themselves. Assigning an MD Only issue to a non-MD is blocked in the controller.

Child tables: Frappe checks only the parent's *role* permission when a child DocType is
queried directly (``get_list(child, parent_doctype=...)``), so each child table that can
hold sensitive data registers its own query condition below.
"""

import frappe

from bbhelp_desk.constants import (
	DEVELOPER_DESIGNATION,
	ISSUE,
	ROLE_MANAGER,
	ROLE_MD,
	ROLE_SENIOR_MANAGER,
	Visibility,
)

UNRESTRICTED = ""
NOTHING = "1=0"


# ---------------------------------------------------------------------------- user context
def get_context(user: str | None = None) -> frappe._dict:
	"""Roles and manager scope for ``user``, memoised for the current request/job."""
	user = user or frappe.session.user
	cache = getattr(frappe.local, "bbhd_perm_ctx", None)
	if cache is None:
		cache = frappe.local.bbhd_perm_ctx = {}
	if user not in cache:
		roles = set(frappe.get_roles(user))
		departments = set()
		manager_all = False
		if ROLE_MANAGER in roles:
			manager_all = bool(frappe.db.get_single_value("Helpdesk Settings", "managers_see_all"))
			departments = set(
				frappe.get_all(
					"Helpdesk Manager Scope",
					filters={"manager": user, "parenttype": "Helpdesk Settings"},
					pluck="department",
				)
			)
		is_developer = bool(
			frappe.db.exists(
				"Employee", {"user_id": user, "status": "Active", "designation": DEVELOPER_DESIGNATION}
			)
		)
		cache[user] = frappe._dict(
			user=user,
			roles=roles,
			is_admin=user == "Administrator",
			is_md=ROLE_MD in roles,
			is_senior=ROLE_SENIOR_MANAGER in roles,
			is_manager=ROLE_MANAGER in roles,
			is_developer=is_developer,
			# a manager who sees every team issue is treated like a senior manager for visibility
			sees_all_shared=ROLE_SENIOR_MANAGER in roles or manager_all,
			departments=departments,
		)
	return cache[user]


def clear_context_cache():
	frappe.local.bbhd_perm_ctx = {}


def is_md(user: str | None = None) -> bool:
	ctx = get_context(user)
	return ctx.is_admin or ctx.is_md


def developer_users() -> set[str]:
	"""Users of active employees with the Software Developer designation."""
	return set(
		frappe.get_all(
			"Employee",
			filters={"status": "Active", "designation": DEVELOPER_DESIGNATION, "user_id": ["is", "set"]},
			pluck="user_id",
		)
	)


def is_management(user: str | None = None) -> bool:
	ctx = get_context(user)
	return ctx.is_admin or ctx.is_md or ctx.is_senior or ctx.is_manager


# ---------------------------------------------------------------------------- issue rules
def can_read_issue(issue, user: str | None = None, management_only: bool = False) -> bool:
	"""Python mirror of :func:`issue_condition`.

	``issue`` is a document or dict with raised_by, visibility, assigned_to, accepted_by, department.
	``management_only`` excludes the "I reported it" path (used for internal remarks and actions).
	"""
	ctx = get_context(user)
	if ctx.is_admin or ctx.is_md:
		return True
	if not management_only and issue.get("raised_by") == ctx.user:
		return True
	if issue.get("visibility") == Visibility.DEVELOPER:
		return ctx.is_developer
	if issue.get("visibility") != Visibility.MANAGEMENT:
		return False
	if ctx.sees_all_shared:
		return True
	if ctx.is_manager:
		return (
			ctx.user in (issue.get("assigned_to"), issue.get("accepted_by"))
			or (issue.get("department") or None) in ctx.departments
		)
	# any employee a manager assigned the issue to handles it
	return issue.get("assigned_to") == ctx.user


def issue_condition(user: str | None = None, management_only: bool = False) -> str:
	ctx = get_context(user)
	if ctx.is_admin or ctx.is_md:
		return UNRESTRICTED

	t = "`tabHelpdesk Issue`"
	me = frappe.db.escape(ctx.user)
	parts = []
	if not management_only:
		parts.append(f"{t}.`raised_by` = {me}")

	if ctx.is_developer:
		parts.append(f"{t}.`visibility` = {frappe.db.escape(Visibility.DEVELOPER)}")

	shared = f"{t}.`visibility` = {frappe.db.escape(Visibility.MANAGEMENT)}"
	if ctx.sees_all_shared:
		parts.append(shared)
	elif ctx.is_manager:
		mine = [f"{t}.`assigned_to` = {me}", f"{t}.`accepted_by` = {me}"]
		if ctx.departments:
			depts = ", ".join(frappe.db.escape(d) for d in sorted(ctx.departments))
			mine.append(f"{t}.`department` in ({depts})")
		parts.append(f"({shared} and ({' or '.join(mine)}))")
	else:
		parts.append(f"({shared} and {t}.`assigned_to` = {me})")

	return f"({' or '.join(parts)})" if parts else NOTHING


def _issues_subquery(user, management_only=False) -> str | None:
	"""SQL selecting permitted issue names, or None when every issue is permitted."""
	cond = issue_condition(user, management_only)
	if cond == UNRESTRICTED:
		return None
	return f"select `tabHelpdesk Issue`.`name` from `tabHelpdesk Issue` where {cond}"


ISSUE_FIELDS = ("raised_by", "visibility", "assigned_to", "accepted_by", "department")


def _load_issue(name):
	return frappe.db.get_value(ISSUE, name, ISSUE_FIELDS, as_dict=True) if name else None


# --------------------------------------------------------------- query condition hooks
def get_issue_conditions(user=None, doctype=None):
	return issue_condition(user)


def _issue_log_condition(table: str, user) -> str:
	sub = _issues_subquery(user)
	return UNRESTRICTED if sub is None else f"`tab{table}`.`issue` in ({sub})"


def get_comment_conditions(user=None, doctype=None):
	readable = _issues_subquery(user)
	if readable is None:
		return UNRESTRICTED
	t = "`tabHelpdesk Comment`"
	manageable = _issues_subquery(user, management_only=True) or "select `name` from `tabHelpdesk Issue`"
	return f"({t}.`issue` in ({readable}) and ({t}.`is_internal` = 0 or {t}.`issue` in ({manageable})))"


def get_status_history_conditions(user=None, doctype=None):
	return _issue_log_condition("Helpdesk Status History", user)


def get_assignment_conditions(user=None, doctype=None):
	return _issue_log_condition("Helpdesk Assignment", user)


def get_feedback_conditions(user=None, doctype=None):
	return _issue_log_condition("Helpdesk Feedback", user)


def get_notification_conditions(user=None, doctype=None):
	ctx = get_context(user)
	if ctx.is_admin or ctx.is_md or "System Manager" in ctx.roles:
		return UNRESTRICTED
	return f"`tabHelpdesk Notification`.`recipient` = {frappe.db.escape(ctx.user)}"


def get_md_task_conditions(user=None, doctype=None):
	ctx = get_context(user)
	if ctx.is_admin or ctx.is_md:
		return UNRESTRICTED
	t = "`tabMD Task`"
	me = frappe.db.escape(ctx.user)
	return f"({t}.`assigned_to` = {me} or {t}.`assigned_by` = {me} or {t}.`owner` = {me})"


def get_shift_handover_conditions(user=None, doctype=None):
	ctx = get_context(user)
	if ctx.is_admin or ctx.is_md or ctx.is_senior:
		return UNRESTRICTED
	t = "`tabShift Handover`"
	me = frappe.db.escape(ctx.user)
	return f"({t}.`owner` = {me} or {t}.`from_user` = {me} or {t}.`to_user` = {me})"


def _parent_subquery(parent_doctype: str, cond: str) -> str:
	where = f" where {cond}" if cond else ""
	return f"select `tab{parent_doctype}`.`name` from `tab{parent_doctype}`{where}"


def get_attachment_conditions(user=None, doctype=None):
	"""Attachment rows are readable only through a parent the user can read."""
	ctx = get_context(user)
	if ctx.is_admin or ctx.is_md:
		return UNRESTRICTED
	t = "`tabHelpdesk Attachment`"
	parents = _file_parent_conditions(user)
	parts = [
		f"({t}.`parenttype` = {frappe.db.escape(dt)} and {t}.`parent` in ({_parent_subquery(dt, cond)}))"
		for dt, cond in parents.items()
	]
	return f"({' or '.join(parts)})"


def get_handover_issue_conditions(user=None, doctype=None):
	cond = get_shift_handover_conditions(user)
	if cond == UNRESTRICTED:
		return UNRESTRICTED
	return f"`tabShift Handover Issue`.`parent` in ({_parent_subquery('Shift Handover', cond)})"


# Staff Suggestion / Staff Announcement: staff have no DocType access; their files are served
# through bbhelp_desk.api.files after the Python rules in the matching service allow it.
ENGAGEMENT_DOCTYPES = ("Staff Suggestion", "Suggestion Comment", "Staff Announcement")
HELPDESK_FILE_PARENTS = (ISSUE, "Helpdesk Comment", "MD Task", "Shift Handover", "Helpdesk Feedback", *ENGAGEMENT_DOCTYPES)


def _file_parent_conditions(user) -> dict[str, str]:
	conds = {
		ISSUE: issue_condition(user),
		"Helpdesk Comment": get_comment_conditions(user),
		"MD Task": get_md_task_conditions(user),
		"Shift Handover": get_shift_handover_conditions(user),
		"Helpdesk Feedback": get_feedback_conditions(user),
	}
	for dt in ENGAGEMENT_DOCTYPES:
		conds[dt] = UNRESTRICTED if is_management(user) else NOTHING
	return conds


def get_file_conditions(user=None, doctype=None):
	"""Extra File rule, ANDed with Frappe's own.

	Frappe lets desk users list every File attached to a DocType they can read at role level,
	which would reveal URLs and parent names of MD Only attachments. Files attached to helpdesk
	records are listed only when the user can read the parent record.
	"""
	ctx = get_context(user)
	if ctx.is_admin or ctx.is_md:
		return UNRESTRICTED
	t = "`tabFile`"
	parents = _file_parent_conditions(user)
	ours = ", ".join(frappe.db.escape(dt) for dt in HELPDESK_FILE_PARENTS)
	parts = [f"ifnull({t}.`attached_to_doctype`, '') not in ({ours})"]
	parts += [
		f"({t}.`attached_to_doctype` = {frappe.db.escape(dt)} and {t}.`attached_to_name` in ({_parent_subquery(dt, cond)}))"
		for dt, cond in parents.items()
	]
	return f"({' or '.join(parts)})"


# ---------------------------------------------------------------- has_permission hooks
# Returning None defers to role permissions; False denies. Hooks can never grant access.
def has_issue_permission(doc, ptype=None, user=None):
	if ptype == "create":
		return None
	return can_read_issue(doc, user)


def has_comment_permission(doc, ptype=None, user=None):
	if ptype == "create":
		return None
	issue = _load_issue(doc.issue)
	if not issue or not can_read_issue(issue, user):
		return False
	if doc.is_internal and not can_read_issue(issue, user, management_only=True):
		return False
	return True


def has_issue_log_permission(doc, ptype=None, user=None):
	if ptype == "create":
		return None
	issue = _load_issue(doc.issue)
	return bool(issue) and can_read_issue(issue, user)


def has_notification_permission(doc, ptype=None, user=None):
	ctx = get_context(user)
	if ctx.is_admin or ctx.is_md or "System Manager" in ctx.roles:
		return None
	return doc.recipient == ctx.user


def has_md_task_permission(doc, ptype=None, user=None):
	ctx = get_context(user)
	if ctx.is_admin or ctx.is_md or ptype == "create":
		return None
	return ctx.user in (doc.assigned_to, doc.assigned_by, doc.owner)


def has_shift_handover_permission(doc, ptype=None, user=None):
	ctx = get_context(user)
	if ctx.is_admin or ctx.is_md or ptype == "create":
		return None
	if ptype in ("write", "delete", "cancel", "submit", "amend"):
		return doc.owner == ctx.user
	if ctx.is_senior:
		return None
	return ctx.user in (doc.owner, doc.from_user, doc.to_user)


# ---------------------------------------------------------------- link search
@frappe.whitelist()
@frappe.validate_and_sanitize_search_inputs
def search_issues(doctype, txt, searchfield, start, page_len, filters):
	"""Link-field search for Helpdesk Issue (registered via ``standard_queries``).

	Frappe's default search skips record rules when the caller sends
	``ignore_user_permissions=1``; this override always goes through get_list, which applies
	:func:`get_issue_conditions`.
	"""
	or_filters = None
	if txt:
		like = f"%{txt}%"
		or_filters = [["name", "like", like], ["subject", "like", like]]
	return frappe.get_list(
		ISSUE,
		filters=filters,
		or_filters=or_filters,
		fields=["name", "subject"],
		order_by="creation desc",
		limit_start=start,
		limit_page_length=page_len,
		as_list=True,
	)
