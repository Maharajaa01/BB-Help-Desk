"""Projects: issues, ideas and tasks can optionally be mapped to a project.

Rules (all enforced here; helpdesk roles only have read access to the DocType in desk):

* Manager, Senior Manager and MD create projects and edit them (name, dates, description,
  status Active / On Hold / Completed);
* everyone using the helpdesk sees the project list and can pick an Active project when they
  report an issue, share an idea or add a task. Choosing a project is never required;
* a project page lists only the issues, ideas and tasks the viewer could already see
  elsewhere (the usual issue, idea and task rules apply to every list and count);
* the project of an existing record can be changed (or cleared) by whoever could set it:
  issue - its reporter or management handling it; idea - its author or management;
  task - whoever may update the task;
* a project can be deleted only while nothing is mapped to it, by its creator or the MD.
"""

import frappe
from frappe import _
from frappe.utils import cint, getdate

from bbhelp_desk import permissions
from bbhelp_desk.constants import ISSUE, Status
from bbhelp_desk.utils import full_name

DT = "Helpdesk Project"
ACTIVE, ON_HOLD, COMPLETED = "Active", "On Hold", "Completed"
STATUSES = (ACTIVE, ON_HOLD, COMPLETED)
MAX_NAME = 140
MAX_DESCRIPTION = 2000
FIELDS = [
	"name",
	"project_name",
	"status",
	"start_date",
	"end_date",
	"description",
	"created_by",
	"created_by_name",
	"creation",
]
LINKABLE = {"issue": ISSUE, "idea": "Staff Suggestion", "task": "Staff Task"}


# ---------------------------------------------------------------------------- helpers
def can_manage(user: str | None = None) -> bool:
	return permissions.is_management(user)


def _require_manage():
	if not can_manage():
		frappe.throw(_("Only a Manager, Senior Manager or the MD can manage projects."), frappe.PermissionError)


def _require_user():
	from bbhelp_desk.services.suggestions import require_helpdesk_user

	require_helpdesk_user()


def _label_cache() -> dict:
	if getattr(frappe.local, "bbhd_project_labels", None) is None:
		frappe.local.bbhd_project_labels = {}
	return frappe.local.bbhd_project_labels


def labels(names) -> dict[str, str]:
	"""{project: project_name}; cached for the request so per-row calls cost nothing."""
	cache = _label_cache()
	names = {n for n in names if n}
	missing = [n for n in names if n not in cache]
	if missing:
		cache.update(dict(frappe.get_all(DT, filters={"name": ["in", missing]}, fields=["name", "project_name"], as_list=True)))
	return {n: cache[n] for n in names if n in cache}


def add_labels(rows):
	"""Set ``project_name`` on list rows that carry ``project``."""
	names = labels(r.get("project") for r in rows)
	for r in rows:
		r["project_name"] = names.get(r.get("project")) if r.get("project") else None
	return rows


def clean_link(project, current: str | None = None) -> str | None:
	"""Validate a project chosen on a form. Empty means "no project" (it is optional).

	New links must point at an Active project; ``current`` (the record's existing project)
	stays allowed even when it is no longer active.
	"""
	project = (project or "").strip() if isinstance(project, str) else ""
	if not project:
		return None
	status = frappe.db.get_value(DT, project, "status")
	if not status:
		frappe.throw(_("That project doesn't exist."))
	if status != ACTIVE and project != current:
		frappe.throw(_("This project is {0}; choose an active project.").format(_(status)))
	return project


def options() -> list[dict]:
	"""Active projects for the pickers (boot data)."""
	return frappe.get_all(
		DT, filters={"status": ACTIVE}, fields=["name", "project_name"], order_by="project_name asc", limit_page_length=500
	)


# ---------------------------------------------------------------------------- counts
def _issue_counts(project: str | None = None) -> dict[str, dict]:
	filters = [["project", "=", project]] if project else [["project", "is", "set"]]
	from bbhelp_desk.services.issues import STATUS_GROUPS

	out: dict[str, dict] = {}
	for r in frappe.get_list(ISSUE, filters=filters, fields=["project", "status", "count(*) as n"], group_by="project, status"):
		c = out.setdefault(r.project, {"total": 0, "open": 0, "groups": {g: 0 for g in STATUS_GROUPS}})
		c["total"] += r.n
		if r.status != Status.RESOLVED:
			c["open"] += r.n
		for group, statuses in STATUS_GROUPS.items():
			if r.status in statuses:
				c["groups"][group] += r.n
	return out


def _idea_counts(user: str, project: str | None = None) -> dict[str, dict]:
	from bbhelp_desk.services.suggestions import VOTABLE, _where

	where, params = _where(user, permissions.is_management(user), project=project)
	params["open"] = VOTABLE
	rows = frappe.db.sql(
		f"""select s.project, count(*) total, sum(s.status in %(open)s) open
		from `tabStaff Suggestion` s where {where} and ifnull(s.project, '') != ''
		group by s.project""",
		params,
		as_dict=True,
	)
	return {r.project: {"total": cint(r.total), "open": cint(r.open)} for r in rows}


def _task_counts(user: str, project: str | None = None) -> dict[str, dict]:
	from bbhelp_desk.services.tasks import ACTIVE as TASK_ACTIVE, visible_condition

	cond, params = visible_condition(user)
	params["active"] = TASK_ACTIVE
	extra = ""
	if project:
		extra = " and t.project = %(project)s"
		params["project"] = project
	rows = frappe.db.sql(
		f"""select t.project, count(*) total, sum(t.status in %(active)s) open
		from `tabStaff Task` t where ifnull(t.project, '') != ''{extra} and {cond}
		group by t.project""",
		params,
		as_dict=True,
	)
	return {r.project: {"total": cint(r.total), "open": cint(r.open)} for r in rows}


def _counts(user: str, project: str | None = None) -> dict[str, dict]:
	"""{project: {issues, ideas, tasks}} over what ``user`` may see."""
	zero = {"total": 0, "open": 0}
	issues, ideas, tasks = _issue_counts(project), _idea_counts(user, project), _task_counts(user, project)
	keys = set(issues) | set(ideas) | set(tasks)
	return {k: {"issues": issues.get(k, zero), "ideas": ideas.get(k, zero), "tasks": tasks.get(k, zero)} for k in keys}


# ---------------------------------------------------------------------------- read
def _row(p, user: str, counts: dict | None = None) -> dict:
	zero = {"total": 0, "open": 0}
	counts = counts or {}
	return {
		"name": p.name,
		"project_name": p.project_name,
		"status": p.status,
		"start_date": p.start_date,
		"end_date": p.end_date,
		"overdue": bool(p.end_date and p.status != COMPLETED and getdate(p.end_date) < getdate()),
		"description": p.description,
		"created_by": {"user": p.created_by, "name": p.created_by_name or full_name(p.created_by)}
		if p.created_by
		else None,
		"creation": p.creation,
		"counts": {k: counts.get(k, zero) for k in ("issues", "ideas", "tasks")},
		"can_edit": can_manage(user),
		"can_delete": permissions.is_md(user) or (can_manage(user) and p.created_by == user),
	}


def list_projects(status: str | None = None, search: str | None = None) -> dict:
	_require_user()
	user = frappe.session.user
	filters = {}
	if status in STATUSES:
		filters["status"] = status
	or_filters = None
	search = (search or "").strip()
	if search:
		or_filters = {"project_name": ["like", f"%{search}%"], "name": ["like", f"%{search}%"]}
	rows = frappe.get_all(
		DT, filters=filters, or_filters=or_filters, fields=FIELDS, order_by="project_name asc", limit_page_length=500
	)
	counts = _counts(user)
	by_status = dict(frappe.get_all(DT, fields=["status", "count(name) as n"], group_by="status", as_list=True))
	return {
		"rows": [_row(p, user, counts.get(p.name)) for p in rows],
		"by_status": {s: by_status.get(s, 0) for s in STATUSES},
		"can_create": can_manage(user),
	}


def _load(name: str):
	p = frappe.db.get_value(DT, name, FIELDS, as_dict=True) if name else None
	if not p:
		frappe.throw(_("Project not found."), frappe.DoesNotExistError)
	return p


def get(name: str) -> dict:
	_require_user()
	user = frappe.session.user
	p = _load(name)
	return _row(p, user, _counts(user, name).get(name))


# ---------------------------------------------------------------------------- write
def _clean(values: dict, current=None) -> dict:
	name = " ".join((values.get("project_name") or "").split())
	if not name:
		frappe.throw(_("Give the project a name."))
	if len(name) > MAX_NAME:
		frappe.throw(_("Keep the project name under {0} characters.").format(MAX_NAME))
	clash = frappe.db.get_value(DT, {"project_name": name, "name": ["!=", current or ""]}, "name")
	if clash:
		frappe.throw(_("A project called {0} already exists.").format(name))
	description = (values.get("description") or "").strip() or None
	if description and len(description) > MAX_DESCRIPTION:
		frappe.throw(_("Please keep the description under {0} characters.").format(MAX_DESCRIPTION))
	out = {
		"project_name": name,
		"description": description,
		"start_date": getdate(values["start_date"]) if values.get("start_date") else None,
		"end_date": getdate(values["end_date"]) if values.get("end_date") else None,
	}
	status = values.get("status")
	if status:
		if status not in STATUSES:
			frappe.throw(_("Choose a status: Active, On Hold or Completed."))
		out["status"] = status
	return out


def create(values: dict) -> dict:
	_require_user()
	_require_manage()
	data = _clean(values)
	data.setdefault("status", ACTIVE)
	doc = frappe.get_doc({"doctype": DT, **data, "created_by": frappe.session.user})
	doc.insert(ignore_permissions=True)
	return get(doc.name)


def update(name: str, values: dict) -> dict:
	_require_user()
	_require_manage()
	_load(name)
	doc = frappe.get_doc(DT, name)
	doc.update(_clean(values, current=name))
	doc.save(ignore_permissions=True)
	_label_cache().pop(name, None)
	return get(name)


def set_status(name: str, status: str) -> dict:
	_require_user()
	_require_manage()
	_load(name)
	if status not in STATUSES:
		frappe.throw(_("Choose a status: Active, On Hold or Completed."))
	doc = frappe.get_doc(DT, name)
	doc.status = status
	doc.save(ignore_permissions=True)
	return {"status": doc.status}


def remove(name: str) -> dict:
	_require_user()
	user = frappe.session.user
	p = _load(name)
	if not (permissions.is_md(user) or (can_manage(user) and p.created_by == user)):
		frappe.throw(_("Only the person who created this project or the MD can delete it."), frappe.PermissionError)
	# on_trash refuses while issues, ideas or tasks are still mapped to it
	frappe.delete_doc(DT, name, ignore_permissions=True)
	return {"removed": name}


# ---------------------------------------------------------------------------- mapping
def can_link_issue(doc, user: str | None = None) -> bool:
	user = user or frappe.session.user
	return doc.get("raised_by") == user or permissions.can_read_issue(doc, user, management_only=True)


def can_link_suggestion(s, user: str | None = None) -> bool:
	user = user or frappe.session.user
	return s.get("submitted_by") == user or permissions.is_management(user)


def set_link(kind: str, name: str, project: str | None = None) -> dict:
	"""Map an existing issue / idea / task to a project, or clear it (empty ``project``)."""
	_require_user()
	user = frappe.session.user
	doctype = LINKABLE.get(kind)
	if not doctype:
		frappe.throw(_("Unknown record type."))

	if kind == "issue":
		doc = frappe.get_doc(ISSUE, name)
		doc.check_permission("read")
		allowed = can_link_issue(doc, user)
	elif kind == "idea":
		from bbhelp_desk.services import suggestions

		s = suggestions._load(name)
		allowed = can_link_suggestion(s, user)
		doc = frappe.get_doc(doctype, name)
	else:
		from bbhelp_desk.services import tasks

		t = tasks._load(name)
		allowed = tasks._can_update(t, user)
		doc = frappe.get_doc(doctype, name)
	if not allowed:
		frappe.throw(_("You can't change the project of this record."), frappe.PermissionError)

	project = clean_link(project, current=doc.project)
	if (doc.project or None) != project:
		# a plain column update: no workflow side effects, no "modified" bump on the record
		frappe.db.set_value(doctype, name, "project", project, update_modified=False)
	return {"project": project, "project_name": labels([project]).get(project) if project else None}
