"""Issue use-cases: create, list, read, comment.

Every function works as ``frappe.session.user`` and relies on Frappe permissions
(get_list / check_permission), which run the rules in ``bbhelp_desk.permissions``.
Workflow actions (accept, assign, solution, confirm, reopen) live in services/workflow.py.
"""

import frappe
from frappe import _
from frappe.utils import cint, get_datetime, now_datetime

from bbhelp_desk import permissions
from bbhelp_desk.constants import ISSUE, Priority, RequestType, Status, Visibility
from bbhelp_desk.services import files, notify, projects
from bbhelp_desk.utils import full_name

ISSUE_MAX_PHOTOS = 6
ISSUE_MAX_DOCS = 5
COMMENT_MAX_PHOTOS = 4

# department is not here: it is always taken from the reporter's Employee record (HelpdeskIssue.before_insert)
CREATE_FIELDS = (
	"issue_type",
	"subject",
	"description",
	"priority",
	"visibility",
	"helpdesk_class",
	"project",
	"app_name",
	"request_type",
)

LIST_FIELDS = [
	"name",
	"subject",
	"issue_type",
	"priority",
	"status",
	"visibility",
	"department",
	"helpdesk_class",
	"project",
	"app_name",
	"request_type",
	"raised_by",
	"employee_name",
	"assigned_to",
	"assigned_to_name",
	"creation",
	"modified",
	"due_by",
	"is_overdue",
	"escalation_level",
]

# Staff-facing groups over the five workflow states.
STATUS_GROUPS = {
	"open": [Status.RECEIVED, Status.IN_PROGRESS, Status.REOPENED],
	"awaiting": [Status.SOLUTION_SUBMITTED],
	"resolved": [Status.RESOLVED],
}


# ---------------------------------------------------------------------------- history
def record_history(issue: str, event: str, from_status=None, to_status=None, remarks=None, user=None):
	user = user or frappe.session.user
	doc = frappe.get_doc(
		{
			"doctype": "Helpdesk Status History",
			"issue": issue,
			"event": event,
			"from_status": from_status,
			"to_status": to_status,
			"changed_by": user,
			"changed_by_name": full_name(user),
			"changed_on": now_datetime(),
			"remarks": remarks,
		}
	)
	doc.flags.via_service = True
	doc.insert(ignore_permissions=True)
	return doc


# ---------------------------------------------------------------------------- create
def create_issue(values: dict, attachments=None):
	values = {k: values.get(k) for k in CREATE_FIELDS if values.get(k) not in (None, "")}
	if values.get("app_name") or values.get("request_type"):
		values.pop("helpdesk_class", None)  # type, priority and visibility are set by the controller
	elif values.get("priority") == Priority.IDEA and values.get("issue_type") in ("Complaint", "Struggle"):
		values["issue_type"] = "Suggestion"
	values["project"] = projects.clean_link(values.get("project"))

	rows = files.claim_staged(attachments, max_photos=ISSUE_MAX_PHOTOS, max_voice=1, max_documents=ISSUE_MAX_DOCS)
	doc = frappe.get_doc({"doctype": ISSUE, **values, "attachments": rows})
	doc.insert()  # role permission "create" is checked here
	files.attach_files(rows, ISSUE, doc.name)
	record_history(doc.name, "Created", to_status=doc.status)
	_notify_created(doc)
	return doc


def _notify_created(doc):
	"""A new report goes to everyone in management who may handle it (MD Only: the MD)."""
	who = doc.employee_name or full_name(doc.raised_by)
	if doc.app_name and doc.request_type == RequestType.FEATURE:
		subject = _("{0} requested a feature in {1} ({2}): {3}").format(who, _(doc.app_name), doc.name, doc.subject)
	elif doc.app_name:
		subject = _("{0}{1} reported an app issue in {2} ({3}): {4}").format(
			_("Urgent: ") if doc.priority == Priority.URGENT else "", who, _(doc.app_name), doc.name, doc.subject
		)
	elif doc.priority == Priority.IDEA:
		subject = _("{0} shared an idea ({1}): {2}").format(who, doc.name, doc.subject)
	elif doc.priority == Priority.URGENT:
		subject = _("Urgent: {0} reported {1}: {2}").format(who, doc.name, doc.subject)
	else:
		subject = _("{0} reported {1}: {2}").format(who, doc.name, doc.subject)
	notify.notify(
		notify.management_users(doc), subject[:240], ISSUE, doc.name, "Issue Created", f"new:{doc.name}"
	)


# ---------------------------------------------------------------------------- list
def list_issues(
	view: str = "mine",
	status: str | None = None,
	priority: str | None = None,
	issue_type: str | None = None,
	search: str | None = None,
	start: int = 0,
	page_length: int = 20,
	project: str | None = None,
	kind: str | None = None,
	app_name: str | None = None,
	request_type: str | None = None,
) -> dict:
	"""``kind``: "app" = only app issues / feature requests, "general" = everything else."""
	user = frappe.session.user
	filters: list = []
	if view == "mine":
		filters.append(["raised_by", "=", user])
	elif view == "assigned":
		if permissions.get_context(user).is_developer:
			# Software Developers also get the issues the MD shared with them
			mine = frappe.get_all(
				ISSUE, or_filters={"assigned_to": user, "visibility": Visibility.DEVELOPER}, pluck="name"
			)
			filters.append(["name", "in", mine or [""]])
		else:
			filters.append(["assigned_to", "=", user])
	elif view != "all":
		frappe.throw(_("Unknown view."))

	if status in STATUS_GROUPS:
		filters.append(["status", "in", STATUS_GROUPS[status]])
	elif status:
		filters.append(["status", "=", status])
	if priority:
		filters.append(["priority", "=", priority])
	if issue_type:
		filters.append(["issue_type", "=", issue_type])
	if project:
		filters.append(["project", "=", project])
	if kind == "app":
		filters.append(["app_name", "is", "set"])
	elif kind == "general":
		filters.append(["app_name", "is", "not set"])
	if app_name:
		filters.append(["app_name", "=", app_name])
	if request_type:
		filters.append(["request_type", "=", request_type])

	or_filters = None
	search = (search or "").strip()
	if search:
		like = f"%{search}%"
		or_filters = [["name", "like", like], ["subject", "like", like], ["employee_name", "like", like]]

	page_length = max(1, min(cint(page_length) or 20, 100))
	start = max(0, cint(start))
	rows = frappe.get_list(
		ISSUE,
		filters=filters,
		or_filters=or_filters,
		fields=LIST_FIELDS,
		order_by="creation desc",
		limit_start=start,
		limit_page_length=page_length,
	)
	total = frappe.get_list(ISSUE, filters=filters, or_filters=or_filters, fields=["count(*) as total"])
	projects.add_labels(rows)
	return {"rows": rows, "total": total[0].total if total else 0, "start": start, "page_length": page_length}


def my_summary() -> dict:
	user = frappe.session.user
	counts = {"open": 0, "awaiting": 0, "resolved": 0}
	for row in frappe.get_list(
		ISSUE, filters={"raised_by": user}, fields=["status", "count(*) as n"], group_by="status"
	):
		for group, statuses in STATUS_GROUPS.items():
			if row.status in statuses:
				counts[group] += row.n
	awaiting = frappe.get_list(
		ISSUE,
		filters={"raised_by": user, "status": Status.SOLUTION_SUBMITTED},
		fields=LIST_FIELDS,
		order_by="solution_submitted_at desc",
		limit_page_length=10,
	)
	recent = frappe.get_list(
		ISSUE, filters={"raised_by": user}, fields=LIST_FIELDS, order_by="creation desc", limit_page_length=5
	)
	from bbhelp_desk.services.suggestions import idea_counts

	out = {"counts": counts, "awaiting": awaiting, "recent": recent, "ideas": idea_counts(user)}
	if permissions.is_management(user):
		out["team"] = team_summary(user)
	out["apps"] = app_summary(user)
	return out


def app_summary(user: str) -> dict:
	"""App issues / feature requests by stage.

	The MD and Software Developers (who handle them) see every one they can read; everyone else
	sees their own reports.
	"""
	ctx = permissions.get_context(user)
	handles = ctx.is_admin or ctx.is_md or ctx.is_developer
	filters = [["app_name", "is", "set"]]
	if not handles:
		filters.append(["raised_by", "=", user])
	counts = {"issues": 0, "features": 0, "awaiting": 0, "resolved": 0}
	for row in frappe.get_list(
		ISSUE, filters=filters, fields=["request_type", "status", "count(*) as n"], group_by="request_type, status"
	):
		if row.status == Status.RESOLVED:
			counts["resolved"] += row.n
		elif row.status == Status.SOLUTION_SUBMITTED:
			counts["awaiting"] += row.n
		elif row.request_type == RequestType.FEATURE:
			counts["features"] += row.n
		else:
			counts["issues"] += row.n
	return {"handles": bool(handles), "counts": counts}


def team_summary(user: str) -> dict:
	"""Open work across the issues this manager may see (permission rules apply via get_list)."""
	by_status = {s: 0 for s in Status.OPEN}
	for row in frappe.get_list(
		ISSUE,
		filters=[["status", "in", Status.OPEN], ["raised_by", "!=", user]],
		fields=["status", "count(*) as n"],
		group_by="status",
	):
		by_status[row.status] = row.n
	waiting = frappe.get_list(
		ISSUE,
		filters=[["status", "in", (Status.RECEIVED, Status.REOPENED)], ["raised_by", "!=", user]],
		fields=LIST_FIELDS,
		order_by="creation asc",
		limit_page_length=50,
	)
	rank = {Priority.URGENT: 0, Priority.NORMAL: 1}
	waiting = sorted(waiting, key=lambda r: rank.get(r.priority, 2))[:8]  # stable: oldest first per priority
	return {"by_status": by_status, "waiting": waiting}


# ---------------------------------------------------------------------------- detail
def _attachment_rows(parenttype: str, parents: list[str]) -> dict[str, list[dict]]:
	if not parents:
		return {}
	out: dict[str, list[dict]] = {}
	for row in frappe.get_all(
		"Helpdesk Attachment",
		filters={"parenttype": parenttype, "parent": ["in", parents]},
		fields=["parent", "attachment_type", "file_url", "duration", "uploaded_by", "uploaded_on"],
		order_by="idx asc",
	):
		out.setdefault(row.pop("parent"), []).append(row)
	return out


def get_issue(name: str) -> dict:
	doc = frappe.get_doc(ISSUE, name)
	doc.check_permission("read")  # raises for anyone outside the rules (incl. MD Only)

	from bbhelp_desk.services import workflow  # imports this module

	user = frappe.session.user
	is_reporter = doc.raised_by == user
	manages = permissions.can_read_issue(doc, user, management_only=True)

	comments = frappe.get_list(
		"Helpdesk Comment",
		filters={"issue": name},
		fields=["name", "comment_type", "is_internal", "content", "commented_by", "commented_by_name", "creation"],
		order_by="creation asc",
	)
	comment_files = _attachment_rows("Helpdesk Comment", [c.name for c in comments])
	for c in comments:
		c.attachments = comment_files.get(c.name, [])

	history = frappe.get_list(
		"Helpdesk Status History",
		filters={"issue": name},
		fields=["event", "from_status", "to_status", "changed_by_name", "changed_on", "remarks"],
		order_by="changed_on asc, creation asc",
	)

	end = doc.resolved_at or now_datetime()
	solution = next((c for c in comments if c.name == doc.current_solution), None)

	data = {
		"name": doc.name,
		"subject": doc.subject,
		"description": doc.description,
		"issue_type": doc.issue_type,
		"priority": doc.priority,
		"visibility": doc.visibility,
		"status": doc.status,
		"department": doc.department,
		"helpdesk_class": doc.helpdesk_class,
		"app_name": doc.app_name,
		"request_type": doc.request_type,
		"project": {"name": doc.project, "project_name": projects.labels([doc.project]).get(doc.project)}
		if doc.project
		else None,
		"reporter": {
			"user": doc.raised_by,
			"name": doc.employee_name or full_name(doc.raised_by),
			"designation": doc.designation,
		},
		"assigned_to": {"user": doc.assigned_to, "name": doc.assigned_to_name} if doc.assigned_to else None,
		"creation": doc.creation,
		"elapsed_seconds": int((get_datetime(end) - get_datetime(doc.creation)).total_seconds()),
		"ack_due_by": doc.ack_due_by,
		"due_by": doc.due_by,
		"acknowledged_at": doc.acknowledged_at,
		"first_response_time": doc.first_response_time,
		"resolved_at": doc.resolved_at,
		"resolution_time": doc.resolution_time,
		"is_overdue": doc.is_overdue,
		"escalation_level": doc.escalation_level,
		"escalated_at": doc.escalated_at,
		"reopen_count": doc.reopen_count,
		"attachments": [
			{"attachment_type": a.attachment_type, "file_url": a.file_url, "duration": a.duration}
			for a in doc.attachments
		],
		"comments": [c for c in comments if c.name != doc.current_solution],
		"solution": solution,
		"history": history,
		"closed_by": next(
			(h.changed_by_name for h in reversed(history) if h.to_status == Status.RESOLVED), None
		)
		if doc.status == Status.RESOLVED
		else None,
		"review": {
			"status": doc.review_status,
			"review_date": doc.review_week,
			"notes": doc.review_notes,
		}
		if doc.priority == Priority.IDEA
		else None,
		"viewer": {
			"is_reporter": is_reporter,
			"is_management": manages,
			# a closed chat stays readable; management may still leave internal remarks
			"can_comment": doc.status != Status.RESOLVED or manages,
			"can_add_internal": manages,
			"can_set_project": projects.can_link_issue(doc, user),
			"actions": workflow.available_actions(doc),
		},
	}
	data["feedback"] = frappe.get_all(
		"Helpdesk Feedback",
		filters={"issue": name},
		fields=["cycle", "verdict", "score", "problem_solved", "feedback", "submitted_on"],
		order_by="submitted_on asc",
		ignore_permissions=True,  # readable by anyone who can read the issue (checked above)
	)
	data["cycle"] = cint(doc.reopen_count) + 1
	if "assign" in data["viewer"]["actions"]:
		data["assignees"] = workflow.assignable_users(doc)
	if doc.visibility == Visibility.MD_ONLY:
		data["confidential"] = True
	return data


# ---------------------------------------------------------------------------- comments
def add_comment(issue: str, content: str | None, attachments=None, internal: bool = False) -> dict:
	doc = frappe.get_doc(ISSUE, issue)
	doc.check_permission("read")
	if doc.status == Status.RESOLVED and not internal:
		frappe.throw(_("This issue is closed. Reopen it to continue the conversation."))

	rows = files.claim_staged(attachments, max_photos=COMMENT_MAX_PHOTOS, max_voice=1)
	comment = frappe.get_doc(
		{
			"doctype": "Helpdesk Comment",
			"issue": issue,
			"comment_type": "Management Remark" if internal else "Comment",
			"content": content,
			"attachments": rows,
		}
	)
	# Authoring rules (internal remarks need management access) are enforced in the controller.
	comment.insert(ignore_permissions=True)
	files.attach_files(rows, "Helpdesk Comment", comment.name)
	if not comment.is_internal:
		_notify_message(doc, comment)
	return {"name": comment.name}


def _notify_message(doc, comment):
	"""A chat message goes to the other side: the reporter, or whoever is handling the issue."""
	user = frappe.session.user
	if user == doc.raised_by:
		recipients = [doc.assigned_to or doc.accepted_by]
	else:
		recipients = [doc.raised_by]
	kind = _("a voice note") if not comment.content and any(r.attachment_type == "Voice" for r in comment.attachments) else (
		_("a photo") if not comment.content else _("a message")
	)
	notify.notify(
		recipients,
		_("{0} sent {1} on {2}").format(full_name(user), kind, doc.name),
		ISSUE,
		doc.name,
		"Issue Message",
		f"msg:{comment.name}",
	)
