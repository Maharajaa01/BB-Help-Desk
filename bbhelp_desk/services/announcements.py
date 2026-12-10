"""Staff announcements: write, publish, read, acknowledge, report.

* Only management (Manager / Senior Manager / MD) can create, edit, publish, archive and see
  reports. Staff have no DocType access; they read through ``feed`` / ``get``.
* On publish, the audience is resolved once into Announcement Acknowledgement rows (one per
  person, unique). That list *is* the audience: a person sees an announcement only if they have
  a row, and reports are measured against it. The publisher is not part of their own audience.
* "Viewed" is recorded when the person opens it; "Acknowledged" only when they press the button,
  and only for themselves.
* Scheduled job (every 5 min): notify announcements whose publish date has arrived, and expire
  announcements past their expiry date.
"""

import frappe
from frappe import _
from frappe.utils import cint, get_datetime, now_datetime

from bbhelp_desk import permissions
from bbhelp_desk.constants import HELPDESK_ROLES, ROLE_MANAGER, ROLE_SENIOR_MANAGER
from bbhelp_desk.services import files, notify
from bbhelp_desk.services.suggestions import file_url, require_helpdesk_user
from bbhelp_desk.utils import full_name

DT = "Staff Announcement"
ACK = "Announcement Acknowledgement"
CATEGORIES = ("General", "Important", "Policy Update", "Meeting", "Holiday", "Academic Update", "Emergency")
PRIORITIES = ("Normal", "Important", "Critical")
AUDIENCES = ("All Staff", "Managers", "Senior Managers", "Specific Departments", "Selected Employees")
LEGACY_AUDIENCES = {"Specific Department": "Specific Departments"}
LIVE = ("Published", "Expired", "Archived")
MAX_PHOTOS, MAX_DOCS, MAX_AUDIO = 6, 5, 1
AUDIO_MAX_SECONDS = 5 * 60

FIELDS = [
	"name",
	"title",
	"description",
	"category",
	"priority",
	"status",
	"pinned",
	"require_acknowledgement",
	"target_audience",
	"department",
	"publish_date",
	"expiry_date",
	"created_by",
	"published_by",
	"published_on",
	"target_count",
	"creation",
]


def _require_management():
	require_helpdesk_user()
	if not permissions.is_management():
		frappe.throw(_("Only the management team can manage announcements."), frappe.PermissionError)


# ---------------------------------------------------------------------------- audience
def _users_with_roles(roles) -> set[str]:
	users = set(frappe.get_all("Has Role", filters={"role": ["in", list(roles)], "parenttype": "User"}, pluck="parent"))
	users -= {"Administrator", "Guest"}
	if not users:
		return set()
	return set(frappe.get_all("User", filters={"name": ["in", list(users)], "enabled": 1}, pluck="name"))


def resolve_audience(doc) -> list[dict]:
	"""People (with a helpdesk login) this announcement goes to."""
	helpdesk_users = _users_with_roles(HELPDESK_ROLES)
	aud = doc.target_audience
	if aud == "All Staff":
		users = helpdesk_users
	elif aud == "Managers":
		users = _users_with_roles([ROLE_MANAGER])
	elif aud == "Senior Managers":
		users = _users_with_roles([ROLE_SENIOR_MANAGER])
	elif aud in ("Specific Departments", "Specific Department"):
		depts = list({r.department for r in doc.selected_departments if r.department} | ({doc.department} if doc.department else set()))
		if not depts:
			frappe.throw(_("Choose at least one department."))
		users = set(
			frappe.get_all(
				"Employee", filters={"department": ["in", depts], "status": "Active", "user_id": ["is", "set"]}, pluck="user_id"
			)
		) & helpdesk_users
	elif aud == "Selected Employees":
		ids = [r.employee for r in doc.selected_employees]
		if not ids:
			frappe.throw(_("Choose at least one employee."))
		users = set(
			frappe.get_all(
				"Employee", filters={"name": ["in", ids], "status": "Active", "user_id": ["is", "set"]}, pluck="user_id"
			)
		) & helpdesk_users
	else:
		frappe.throw(_("Choose the audience."))
	users.discard(frappe.session.user)

	emps = {
		e.user_id: e
		for e in frappe.get_all(
			"Employee",
			filters={"user_id": ["in", list(users) or [""]], "status": "Active"},
			fields=["name", "employee_name", "department", "user_id"],
		)
	}
	out = []
	for u in sorted(users):
		e = emps.get(u)
		out.append(
			{
				"user": u,
				"employee": e.name if e else None,
				"employee_name": (e.employee_name if e else None) or full_name(u),
				"department": e.department if e else None,
			}
		)
	return out


# ---------------------------------------------------------------------------- write
def _clean(values: dict) -> dict:
	title = (values.get("title") or "").strip()
	description = (values.get("description") or "").strip()
	if not title:
		frappe.throw(_("Give the announcement a title."))
	if len(title) > 140:
		frappe.throw(_("Keep the title under 140 characters."))
	if not description:
		frappe.throw(_("Write the announcement."))
	if len(description) > 10000:
		frappe.throw(_("The announcement is too long."))
	out = {
		"title": title,
		"description": description,
		"category": values.get("category") if values.get("category") in CATEGORIES else "General",
		"priority": values.get("priority") if values.get("priority") in PRIORITIES else "Normal",
		"pinned": 1 if cint(values.get("pinned")) else 0,
		"require_acknowledgement": 1 if cint(values.get("require_acknowledgement")) else 0,
		"publish_date": get_datetime(values.get("publish_date")) if values.get("publish_date") else None,
		"expiry_date": get_datetime(values.get("expiry_date")) if values.get("expiry_date") else None,
	}
	aud = values.get("target_audience") or "All Staff"
	aud = LEGACY_AUDIENCES.get(aud, aud)
	if aud not in AUDIENCES:
		frappe.throw(_("Choose the audience."))
	out["target_audience"] = aud
	out["department"] = None  # legacy single department; replaced by selected_departments

	departments = _id_list(values, "selected_departments") if aud == "Specific Departments" else []
	if aud == "Specific Departments" and not departments and values.get("department"):
		departments = [values.get("department")]  # older clients
	valid = set(frappe.get_all("Department", filters={"name": ["in", departments or [""]]}, pluck="name"))
	if any(d not in valid for d in departments):
		frappe.throw(_("Unknown department."))
	out["selected_departments"] = [{"department": d} for d in departments]

	employees = _id_list(values, "selected_employees") if aud == "Selected Employees" else []
	active = {
		e.name: e.employee_name
		for e in frappe.get_all(
			"Employee", filters={"name": ["in", employees or [""]], "status": "Active"}, fields=["name", "employee_name"]
		)
	}
	out["selected_employees"] = [{"employee": e, "employee_name": active[e]} for e in employees if e in active]
	return out


def _id_list(values: dict, key: str) -> list[str]:
	"""Unique, non-empty names from a JSON list (order kept)."""
	items = frappe.parse_json(values.get(key) or "[]")
	if not isinstance(items, list):
		frappe.throw(_("Invalid selection."))
	return list(dict.fromkeys(str(x).strip() for x in items if x and str(x).strip()))


def save(values: dict, name: str | None = None, attachments=None, keep_attachments=None) -> dict:
	"""Create or edit. A published announcement keeps its audience; only content can change."""
	_require_management()
	values = frappe.parse_json(values) if isinstance(values, str) else values
	data = _clean(values or {})
	new_rows = files.claim_staged(
		attachments,
		max_photos=MAX_PHOTOS,
		max_voice=MAX_AUDIO,
		max_documents=MAX_DOCS,
		max_voice_seconds=AUDIO_MAX_SECONDS,
	)

	if name:
		doc = frappe.get_doc(DT, name, for_update=True)
		if doc.status == "Archived":
			frappe.throw(_("Archived announcements can't be edited."))
		if doc.status != "Draft":
			for f in ("target_audience", "department", "selected_departments", "selected_employees", "publish_date"):
				data.pop(f, None)  # the audience was fixed at publish time
		keep = set(frappe.parse_json(keep_attachments) or []) if keep_attachments is not None else None
		tables = ("selected_departments", "selected_employees")
		doc.update({k: v for k, v in data.items() if k not in tables})
		for t in tables:
			if t in data:
				doc.set(t, data[t])
		if keep is not None:
			doc.set("attachments", [r for r in doc.attachments if r.file_url in keep])
	else:
		doc = frappe.get_doc({"doctype": DT, **data, "status": "Draft", "created_by": frappe.session.user})
	for r in new_rows:
		doc.append("attachments", r)
	if len([r for r in doc.attachments if r.attachment_type == "Photo"]) > MAX_PHOTOS:
		frappe.throw(_("You can add up to {0} photos.").format(MAX_PHOTOS))
	if len([r for r in doc.attachments if r.attachment_type == "Voice"]) > MAX_AUDIO:
		frappe.throw(_("You can add only one audio clip. Remove the current one first."))
	if len([r for r in doc.attachments if r.attachment_type == "File"]) > MAX_DOCS:
		frappe.throw(_("You can add up to {0} PDF documents.").format(MAX_DOCS))

	doc.flags.via_service = True
	doc.save(ignore_permissions=True) if name else doc.insert(ignore_permissions=True)
	files.attach_files(new_rows, DT, doc.name)
	return {"name": doc.name, "status": doc.status}


def publish(name: str) -> dict:
	_require_management()
	doc = frappe.get_doc(DT, name, for_update=True)
	if doc.status != "Draft":
		frappe.throw(_("This announcement is already published."))
	now = now_datetime()
	if not doc.publish_date or get_datetime(doc.publish_date) < now:
		doc.publish_date = now
	if doc.expiry_date and get_datetime(doc.expiry_date) <= get_datetime(doc.publish_date):
		frappe.throw(_("The expiry date must be after the publish date."))
	audience = resolve_audience(doc)
	if not audience:
		frappe.throw(_("Nobody in this audience uses BB Helpdesk yet."))

	for a in audience:
		row = frappe.get_doc({"doctype": ACK, "announcement": name, **a})
		row.insert(ignore_permissions=True)
	doc.status = "Published"
	doc.published_by = frappe.session.user
	doc.published_on = now
	doc.target_count = len(audience)
	doc.flags.via_service = True
	doc.save(ignore_permissions=True)
	if get_datetime(doc.publish_date) <= now:
		_notify_audience(doc)
	return {"status": doc.status, "target_count": doc.target_count}


def _notify_audience(doc):
	users = frappe.get_all(ACK, filters={"announcement": doc.name}, pluck="user")
	prefix = {"Critical": _("Critical: "), "Important": _("Important: ")}.get(doc.priority, "")
	notify.notify(
		users,
		f"{prefix}{doc.title}",
		DT,
		doc.name,
		"Announcement Published",
		f"ann:{doc.name}:published",
		from_user=doc.published_by,
	)
	frappe.db.set_value(DT, doc.name, "notified", 1, update_modified=False)


def archive(name: str, archived: int = 1) -> dict:
	_require_management()
	doc = frappe.get_doc(DT, name, for_update=True)
	if cint(archived):
		if doc.status == "Draft":
			frappe.throw(_("Delete a draft instead of archiving it."))
		doc.status = "Archived"
	else:
		if doc.status != "Archived":
			frappe.throw(_("This announcement isn't archived."))
		expired = doc.expiry_date and get_datetime(doc.expiry_date) <= now_datetime()
		doc.status = "Expired" if expired else "Published"
	doc.flags.via_service = True
	doc.save(ignore_permissions=True)
	return {"status": doc.status}


def delete_draft(name: str) -> dict:
	_require_management()
	if frappe.db.get_value(DT, name, "status") != "Draft":
		frappe.throw(_("Only drafts can be deleted. Archive published announcements instead."))
	frappe.delete_doc(DT, name, ignore_permissions=True)
	return {"deleted": name}


def run_schedule():
	"""Scheduler: notify announcements whose publish time has come; expire old ones."""
	now = now_datetime()
	for name in frappe.get_all(
		DT, filters={"status": "Published", "notified": 0, "publish_date": ["<=", now]}, pluck="name"
	):
		_notify_audience(frappe.get_doc(DT, name))
	for name in frappe.get_all(
		DT, filters={"status": "Published", "expiry_date": ["is", "set"]}, fields=["name", "expiry_date"]
	):
		if get_datetime(name.expiry_date) <= now:
			frappe.db.set_value(DT, name.name, "status", "Expired")
	# the scheduler commits after the job


# ---------------------------------------------------------------------------- read
def _ack_row(name, user):
	return frappe.db.get_value(ACK, {"announcement": name, "user": user}, ["name", "viewed_at", "acknowledged_at"], as_dict=True)


def _card(a, ack, manages=False) -> dict:
	return {
		"name": a.name,
		"title": a.title,
		"excerpt": (a.description or "")[:240],
		"category": a.category,
		"priority": a.priority,
		"status": a.status,
		"pinned": cint(a.pinned),
		"require_acknowledgement": cint(a.require_acknowledgement),
		"publish_date": a.publish_date,
		"expiry_date": a.expiry_date,
		"author": full_name(a.published_by or a.created_by),
		"viewed": bool(ack and ack.viewed_at),
		"acknowledged": bool(ack and ack.acknowledged_at),
		"attachment_count": frappe.db.count("Helpdesk Attachment", {"parenttype": DT, "parent": a.name}),
	}


def feed(section: str = "recent", search: str | None = None, start: int = 0, page_length: int = 20) -> dict:
	"""The signed-in person's announcements (only those addressed to them)."""
	require_helpdesk_user()
	user = frappe.session.user
	params = {"me": user, "now": now_datetime(), "start": max(0, cint(start)), "len": max(1, min(cint(page_length) or 20, 50))}
	where = ["k.user = %(me)s", "a.publish_date <= %(now)s"]
	important = "(a.pinned = 1 or a.priority in ('Important', 'Critical') or (a.require_acknowledgement = 1 and k.acknowledged_at is null))"
	if section == "important":
		where += ["a.status = 'Published'", important]
	elif section == "archived":
		where.append("a.status in ('Expired', 'Archived')")
	else:
		where += ["a.status = 'Published'", f"not {important}"]
	search = (search or "").strip()
	if search:
		params["q"] = f"%{search}%"
		where.append("(a.title like %(q)s or a.description like %(q)s)")
	cond = " and ".join(where)
	cols = ", ".join(f"a.`{f}`" for f in FIELDS)
	rows = frappe.db.sql(
		f"""select {cols}, k.viewed_at, k.acknowledged_at from `tabStaff Announcement` a
		join `tabAnnouncement Acknowledgement` k on k.announcement = a.name
		where {cond}
		order by a.pinned desc, field(a.priority, 'Critical', 'Important', 'Normal'), a.publish_date desc
		limit %(start)s, %(len)s""",
		params,
		as_dict=True,
	)
	total = frappe.db.sql(
		f"""select count(*) from `tabStaff Announcement` a
		join `tabAnnouncement Acknowledgement` k on k.announcement = a.name where {cond}""",
		params,
	)[0][0]
	return {"rows": [_card(r, r) for r in rows], "total": total, "start": params["start"]}


def pending_critical() -> list[dict]:
	"""Live announcements the person still has to acknowledge, or critical ones not yet opened."""
	user = frappe.session.user
	rows = frappe.db.sql(
		"""select a.name, a.title, a.priority, a.require_acknowledgement from `tabStaff Announcement` a
		join `tabAnnouncement Acknowledgement` k on k.announcement = a.name
		where k.user = %(me)s and a.status = 'Published' and a.publish_date <= %(now)s
		and ((a.require_acknowledgement = 1 and k.acknowledged_at is null)
			or (a.priority = 'Critical' and k.viewed_at is null))
		order by field(a.priority, 'Critical', 'Important', 'Normal'), a.publish_date desc limit 5""",
		{"me": user, "now": now_datetime()},
		as_dict=True,
	)
	return rows


def get(name: str) -> dict:
	require_helpdesk_user()
	user = frappe.session.user
	manages = permissions.is_management(user)
	a = frappe.db.get_value(DT, name, FIELDS, as_dict=True)
	ack = _ack_row(name, user) if a else None
	live = a and a.status in LIVE and a.publish_date and get_datetime(a.publish_date) <= now_datetime()
	if not a or not (manages or (ack and live)):
		frappe.throw(_("This announcement isn't available."), frappe.DoesNotExistError)

	if ack and live and not ack.viewed_at:
		frappe.db.set_value(ACK, ack.name, "viewed_at", now_datetime(), update_modified=False)
		ack.viewed_at = now_datetime()

	data = _card(a, ack, manages)
	data["description"] = a.description
	data["attachments"] = [
		{"attachment_type": r.attachment_type, "file_url": file_url(DT, name, r.file_url), "duration": r.duration}
		for r in frappe.get_all(
			"Helpdesk Attachment",
			filters={"parenttype": DT, "parent": name},
			fields=["attachment_type", "file_url", "duration"],
			order_by="idx asc",
		)
	]
	data["is_recipient"] = bool(ack)
	data["can_acknowledge"] = bool(ack and live and a.require_acknowledgement and not ack.acknowledged_at and a.status != "Archived")
	data["acknowledged_at"] = ack.acknowledged_at if ack else None
	data["can_manage"] = manages
	if manages:
		data.update(
			{
				"target_audience": a.target_audience,
				"department": a.department,
				"selected_departments": [
					d
					for d in dict.fromkeys(
						frappe.get_all(
							"Announcement Department", filters={"parent": name, "parenttype": DT}, pluck="department", order_by="idx"
						)
						+ ([a.department] if a.department else [])
					)
				],
				"selected_employees": frappe.get_all(
					"Announcement Employee", filters={"parent": name, "parenttype": DT}, fields=["employee", "employee_name"], order_by="idx"
				),
				"raw_attachments": frappe.get_all(
					"Helpdesk Attachment",
					filters={"parenttype": DT, "parent": name},
					fields=["attachment_type", "file_url", "duration"],
					order_by="idx",
				),
				"stats": stats(name),
			}
		)
	return data


def get_access(name):
	"""Raise unless the signed-in person may see this announcement (used by the file endpoint)."""
	require_helpdesk_user()
	user = frappe.session.user
	a = frappe.db.get_value(DT, name, ["status", "publish_date"], as_dict=True)
	if not a:
		raise frappe.DoesNotExistError
	if permissions.is_management(user):
		return a
	live = a.status in LIVE and a.publish_date and get_datetime(a.publish_date) <= now_datetime()
	if not (live and _ack_row(name, user)):
		raise frappe.DoesNotExistError
	return a


def acknowledge(name: str) -> dict:
	"""'I have read and understood' — for the signed-in person only."""
	require_helpdesk_user()
	user = frappe.session.user
	a = frappe.db.get_value(DT, name, ["status", "publish_date", "require_acknowledgement"], as_dict=True)
	ack = _ack_row(name, user) if a else None
	if not ack or a.status not in ("Published", "Expired") or get_datetime(a.publish_date) > now_datetime():
		frappe.throw(_("This announcement isn't available."), frappe.DoesNotExistError)
	if not a.require_acknowledgement:
		frappe.throw(_("This announcement doesn't need an acknowledgement."))
	if not ack.acknowledged_at:
		now = now_datetime()
		frappe.db.set_value(ACK, ack.name, {"acknowledged_at": now, "viewed_at": ack.viewed_at or now}, update_modified=False)
		ack.acknowledged_at = now
	return {"acknowledged_at": ack.acknowledged_at}


# ---------------------------------------------------------------------------- management
def _ack_required(name: str | None = None) -> list[str]:
	f = {"require_acknowledgement": 1}
	if name:
		f["name"] = name
	return frappe.get_all(DT, filters=f, pluck="name") or [""]


def stats(name: str | None = None, department: str | None = None) -> dict:
	filters = {}
	if name:
		filters["announcement"] = name
	if department:
		filters["department"] = department
	target = frappe.db.count(ACK, filters)
	viewed = frappe.db.count(ACK, {**filters, "viewed_at": ["is", "set"]})
	# acknowledgement only counts for announcements that asked for it
	ack_filters = {**filters, "announcement": ["in", _ack_required(name)]}
	ack_target = frappe.db.count(ACK, ack_filters)
	acked = frappe.db.count(ACK, {**ack_filters, "acknowledged_at": ["is", "set"]})
	return {
		"target": target,
		"viewed": viewed,
		"acknowledged": acked,
		"not_viewed": target - viewed,
		"not_acknowledged": ack_target - acked,
		"ack_percent": round(acked * 100 / ack_target, 1) if ack_target else 0,
		"view_percent": round(viewed * 100 / target, 1) if target else 0,
	}


def manage_list(status: str | None = None, search: str | None = None, start: int = 0, page_length: int = 20) -> dict:
	_require_management()
	filters = {}
	if status in ("Draft", "Published", "Expired", "Archived"):
		filters["status"] = status
	or_filters = None
	if (search or "").strip():
		like = f"%{search.strip()}%"
		or_filters = [["title", "like", like], ["name", "like", like]]
	start, page_length = max(0, cint(start)), max(1, min(cint(page_length) or 20, 50))
	rows = frappe.get_all(
		DT, filters=filters, or_filters=or_filters, fields=FIELDS, order_by="creation desc", limit_start=start, limit_page_length=page_length
	)
	total = len(frappe.get_all(DT, filters=filters, or_filters=or_filters, pluck="name"))
	out = []
	for a in rows:
		card = _card(a, None, True)
		card["stats"] = stats(a.name) if a.status != "Draft" else None
		card["target_audience"] = a.target_audience
		out.append(card)
	return {"rows": out, "total": total, "start": start}


def report(
	announcement: str | None = None,
	department: str | None = None,
	employee: str | None = None,
	ack_status: str | None = None,
	start: int = 0,
	page_length: int = 50,
) -> dict:
	"""Employee-wise view/acknowledgement report."""
	_require_management()
	filters = {}
	if announcement:
		filters["announcement"] = announcement
	if department:
		filters["department"] = department
	if employee:
		filters["employee"] = employee
	if ack_status in ("acknowledged", "not_acknowledged"):
		required = _ack_required(announcement)
		filters["announcement"] = ["in", required]
		filters["acknowledged_at"] = ["is", "set"] if ack_status == "acknowledged" else ["is", "not set"]
	elif ack_status == "not_viewed":
		filters["viewed_at"] = ["is", "not set"]
	elif ack_status == "viewed":
		filters["viewed_at"] = ["is", "set"]
	start, page_length = max(0, cint(start)), max(1, min(cint(page_length) or 50, 200))
	rows = frappe.get_all(
		ACK,
		filters=filters,
		fields=["announcement", "user", "employee", "employee_name", "department", "viewed_at", "acknowledged_at"],
		order_by="employee_name asc, creation desc",
		limit_start=start,
		limit_page_length=page_length,
	)
	titles = {
		r.name: r for r in frappe.get_all(DT, filters={"name": ["in", list({r.announcement for r in rows}) or [""]]}, fields=["name", "title", "require_acknowledgement"])
	}
	for r in rows:
		t = titles.get(r.announcement)
		r["title"] = t.title if t else r.announcement
		r["require_acknowledgement"] = cint(t.require_acknowledgement) if t else 0
		r.pop("user")
	return {
		"rows": rows,
		"total": frappe.db.count(ACK, filters),
		"start": start,
		"summary": stats(announcement, department),
		"announcements": frappe.get_all(
			DT, filters={"status": ["in", LIVE]}, fields=["name", "title"], order_by="publish_date desc", limit_page_length=100
		),
	}
