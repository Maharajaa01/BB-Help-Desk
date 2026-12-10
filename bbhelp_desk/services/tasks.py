"""Task management: who is working on what, designation-wise.

Rules (all enforced here; no helpdesk role has DocType access to Staff Task):

* everyone can add a task for themselves;
* only management can give a task to someone else. The MD can give tasks to everyone;
  managers and senior managers to everyone except the MD (same rule as to-dos);
* a task belongs to the designation of the person working on it (their Employee record);
* management sees every task, designation-wise. Tasks the MD is working on, and tasks of the
  departments in ``constants.MD_ONLY_TASK_DEPARTMENTS`` (IT Team), are shown to the MD only.
  Staff see the tasks they work on (or created);
* the person working on a task, the person who gave it, or the MD can change its status;
* a task a manager or senior manager gives to someone else is closed by the giver: the worker's
  "Done" moves it to Awaiting Closure (still open), and only the giver (or the MD) completes it
  or sends it back. Once closed, the worker can no longer reopen it;
  the person who gave it (or the MD) can remove it;
* phone numbers are returned only for the two people on a task the caller can already see.
"""

import hashlib
import io
import re
from urllib.parse import urlencode

import frappe
from frappe import _
from frappe.utils import getdate, now_datetime, strip_html_tags, today

from bbhelp_desk import permissions
from bbhelp_desk.constants import MD_ONLY_TASK_DEPARTMENTS
from bbhelp_desk.services import notify, projects
from bbhelp_desk.services.todos import _givable_users, _helpdesk_users, _md_users
from bbhelp_desk.utils import display_names, full_name, named_users

TASK = "Staff Task"
PENDING, IN_PROGRESS, AWAITING, COMPLETED = "Pending", "In Progress", "Awaiting Closure", "Completed"
STATUSES = (PENDING, IN_PROGRESS, AWAITING, COMPLETED)
# still open: shown under "To do" and counted as pending work
ACTIVE = (PENDING, IN_PROGRESS, AWAITING)
# work not yet done by the worker (what can be overdue)
UNDONE = (PENDING, IN_PROGRESS)
MAX_TITLE = 500
MAX_BULK = 50
NO_DESIGNATION = ""
# who the task came from (asked when the task is created)
GIVEN_BY_MD, GIVEN_BY_SENIOR, GIVEN_BY_MANAGER, GIVEN_BY_SELF = "MD", "Senior Manager", "Manager", "Self"
GIVEN_BY = (GIVEN_BY_SENIOR, GIVEN_BY_MANAGER, GIVEN_BY_MD, GIVEN_BY_SELF)
FIELDS = [
	"name",
	"title",
	"status",
	"due_date",
	"project",
	"department",
	"designation",
	"assigned_to",
	"assigned_by",
	"given_by",
	"needs_closure",
	"submitted_at",
	"completed_at",
	"creation",
]


# ---------------------------------------------------------------------------- visibility
def _md_only_departments() -> list[str]:
	"""Department names whose tasks only the MD sees on the board."""
	if not MD_ONLY_TASK_DEPARTMENTS or not frappe.db.exists("DocType", "Department"):
		return []
	names = set(
		frappe.get_all(
			"Department",
			or_filters={
				"name": ["in", MD_ONLY_TASK_DEPARTMENTS],
				"department_name": ["in", MD_ONLY_TASK_DEPARTMENTS],
			},
			pluck="name",
		)
	)
	return sorted(names)


def _hidden_assignees(user: str) -> list[str]:
	"""People whose tasks ``user`` (a manager) must not see on the board: the MD's and those of
	the MD-only departments (IT Team), unless ``user`` is the MD."""
	if permissions.is_md(user):
		return []
	hidden = set(_md_users())
	departments = _md_only_departments()
	if departments and frappe.db.exists("DocType", "Employee"):
		hidden.update(
			frappe.get_all(
				"Employee",
				filters={"department": ["in", departments], "status": "Active", "user_id": ["is", "set"]},
				pluck="user_id",
			)
		)
	return sorted(hidden - {user})


def _hidden_departments(user: str) -> list[str]:
	return [] if permissions.is_md(user) else _md_only_departments()


def _can_see(t, user: str) -> bool:
	if user in (t.assigned_to, t.assigned_by):
		return True
	return (
		permissions.is_management(user)
		and t.assigned_to not in _hidden_assignees(user)
		and (t.department or "") not in _hidden_departments(user)
	)


def visible_condition(user: str, alias: str = "t") -> tuple[str, dict]:
	"""SQL mirror of :func:`_can_see` over ``tabStaff Task`` aliased ``alias``."""
	params = {"tk_me": user}
	mine = f"({alias}.assigned_to = %(tk_me)s or {alias}.assigned_by = %(tk_me)s)"
	if not permissions.is_management(user):
		return mine, params
	board = []
	hidden = _hidden_assignees(user)
	if hidden:
		board.append(f"{alias}.assigned_to not in %(tk_hidden)s")
		params["tk_hidden"] = tuple(hidden)
	departments = _hidden_departments(user)
	if departments:
		board.append(f"ifnull({alias}.department, '') not in %(tk_depts)s")
		params["tk_depts"] = tuple(departments)
	if not board:
		return "1=1", params
	return f"({mine} or ({' and '.join(board)}))", params


def _board_filters(user: str) -> list:
	filters = []
	hidden = _hidden_assignees(user)
	if hidden:
		filters.append(["assigned_to", "not in", hidden])
	# also tasks filed under the department before the person moved out of it
	departments = _hidden_departments(user)
	if departments:
		filters.append(["department", "not in", departments])
	return filters


def _require_management():
	if not permissions.is_management():
		frappe.throw(_("Only the management team can see everyone's tasks."), frappe.PermissionError)


# ---------------------------------------------------------------------------- rows
def _phones(users) -> dict[str, str]:
	users = [u for u in set(users) if u]
	if not users or not frappe.db.exists("DocType", "Employee"):
		return {}
	out = {}
	for e in frappe.get_all(
		"Employee",
		filters={"user_id": ["in", users], "status": "Active"},
		fields=["user_id", "cell_number"],
	):
		number = re.sub(r"[^\d+]", "", e.cell_number or "")
		if len(number) >= 7:
			out[e.user_id] = number
	return out


# ---------------------------------------------------------------------------- photos
PHOTO_SIZE = 360  # px, square; sharp at 2x+ for the large photo on an employee's page


def _photo_sources(users) -> dict[str, str]:
	"""user -> image file URL: the Employee photo, else the User's profile picture."""
	users = [u for u in set(users) if u]
	if not users:
		return {}
	out = {}
	for u, image in frappe.get_all(
		"User", filters={"name": ["in", users], "user_image": ["is", "set"]}, fields=["name", "user_image"], as_list=True
	):
		out[u] = image
	if frappe.db.exists("DocType", "Employee"):
		for u, image in frappe.get_all(
			"Employee",
			filters={"user_id": ["in", users], "status": "Active", "image": ["is", "set"]},
			fields=["user_id", "image"],
			as_list=True,
		):
			out[u] = image
	return out


def _photos(users) -> dict[str, str]:
	"""user -> URL the app can show. Private files go through ``api.tasks.photo`` (permission
	checked, thumbnailed); ``v`` changes when the photo does so a new one is never served stale."""
	out = {}
	for u, src in _photo_sources(users).items():
		if src.startswith(("http://", "https://")):
			out[u] = src
			continue
		v = hashlib.md5(f"{src}:{PHOTO_SIZE}".encode()).hexdigest()[:8]
		out[u] = f"/api/method/bbhelp_desk.api.tasks.photo?{urlencode({'user': u, 'v': v})}"
	return out


def _thumbnail(content: bytes) -> bytes:
	"""A square JPEG: upright, head and shoulders (ID photos keep the face in the upper part)."""
	from PIL import Image, ImageOps

	im = Image.open(io.BytesIO(content))
	im = ImageOps.exif_transpose(im)
	if im.mode in ("RGBA", "LA", "P"):
		im = im.convert("RGBA")
		bg = Image.new("RGB", im.size, (255, 255, 255))
		bg.paste(im, mask=im.split()[-1])
		im = bg
	else:
		im = im.convert("RGB")
	w, h = im.size
	# a little tighter than the full width so the face reads well, starting just above the head
	side = int(min(w, h) * 0.88)
	left = (w - side) // 2
	top = min(int(h * 0.02), h - side)
	im = im.crop((left, top, left + side, top + side))
	if side > PHOTO_SIZE:
		im = im.resize((PHOTO_SIZE, PHOTO_SIZE), Image.LANCZOS)
	buf = io.BytesIO()
	im.save(buf, "JPEG", quality=85, optimize=True)
	return buf.getvalue()


def photo(user: str):
	"""Stream a person's photo. Management may see anyone's (bar the MD's, as on the board);
	everyone may see their own."""
	me = frappe.session.user
	if user != me:
		from bbhelp_desk.services import duty

		if not permissions.is_management(me) and duty.can_see_photo(me, user):
			pass  # duty members see each other on the street view
		else:
			_require_management()
			if user in _hidden_assignees(me):
				raise frappe.DoesNotExistError
	src = _photo_sources([user]).get(user)
	if not src or src.startswith(("http://", "https://")):
		raise frappe.DoesNotExistError

	key = f"bbhelp_desk:photo:{PHOTO_SIZE}:{hashlib.md5(src.encode()).hexdigest()}"
	data = frappe.cache.get_value(key)
	if not data:
		name = frappe.db.get_value("File", {"file_url": src}, "name")
		if not name:
			raise frappe.DoesNotExistError
		try:
			data = _thumbnail(frappe.get_doc("File", name).get_content())
		except Exception:
			# not an image we can read: better no photo than a broken one
			raise frappe.DoesNotExistError
		frappe.cache.set_value(key, data, expires_in_sec=7 * 24 * 3600)

	frappe.local.response.update(
		{
			"type": "download",
			"filename": "photo.jpg",
			"filecontent": data,
			"content_type": "image/jpeg",
			"display_content_as": "inline",
		}
	)


# ---------------------------------------------------------------------------- rows
def _rows(tasks, user: str) -> list[dict]:
	people_on = [u for t in tasks for u in (t.assigned_to, t.assigned_by)]
	phones = _phones(people_on)
	display_names(people_on)  # one query; person() then reads the cache
	# only management may load other people's photos
	photos = _photos(people_on) if permissions.is_management(user) else {}
	is_md = permissions.is_md(user)
	now = getdate(today())
	project_names = projects.labels(t.project for t in tasks)

	def person(u):
		if not u:
			return None
		# no need to offer a call to yourself
		return {"user": u, "name": full_name(u), "phone": phones.get(u) if u != user else None, "photo": photos.get(u)}

	return [
		{
			"name": t.name,
			"title": t.title,
			"status": t.status,
			"due_date": t.due_date,
			"project": t.project or None,
			"project_name": project_names.get(t.project) if t.project else None,
			"overdue": bool(t.due_date and t.status in UNDONE and getdate(t.due_date) < now),
			"department": t.department or "",
			"designation": t.designation or NO_DESIGNATION,
			"assigned_to": person(t.assigned_to),
			"assigned_by": person(t.assigned_by),
			"given_by": t.given_by or "",
			"own": t.assigned_to == t.assigned_by,
			"mine": t.assigned_to == user,
			"needs_closure": bool(t.needs_closure),
			"can_update": _can_update(t, user, is_md),
			"can_close": _can_close(t, user, is_md),
			"can_remove": is_md or user == t.assigned_by,
			"submitted_at": t.submitted_at,
			"completed_at": t.completed_at,
			"creation": t.creation,
		}
		for t in tasks
	]


def _counts(user: str) -> dict:
	active = ["in", ACTIVE]
	return {
		"mine": frappe.db.count(TASK, {"status": active, "assigned_to": user}),
		"given": frappe.db.count(TASK, {"status": active, "assigned_by": user, "assigned_to": ["!=", user]}),
		# done by the worker, waiting for the caller to close
		"to_close": frappe.db.count(TASK, {"status": AWAITING, "assigned_by": user, "assigned_to": ["!=", user]}),
	}


# ---------------------------------------------------------------------------- read
def board() -> dict:
	"""Designation-wise task counts (management), plus the caller's own counts."""
	user = frappe.session.user
	out = {"counts": _counts(user), "designations": []}
	if not permissions.is_management(user):
		return out

	stats: dict[str, dict] = {}

	def bucket(designation):
		key = designation or NO_DESIGNATION
		return stats.setdefault(
			key,
			{
				"designation": key,
				"pending": 0,
				"in_progress": 0,
				"awaiting": 0,
				"completed": 0,
				"overdue": 0,
				"employees": 0,
			},
		)

	# every designation that has staff shows up, even with nothing to do; "employees" counts the
	# people listed when the designation is opened (active, with a working login)
	if frappe.db.exists("DocType", "Employee"):
		hidden = set(_hidden_assignees(user))
		emps = frappe.get_all(
			"Employee",
			filters={"status": "Active", "user_id": ["is", "set"], "designation": ["is", "set"]},
			fields=["designation", "user_id"],
		)
		enabled = _enabled_users(e.user_id for e in emps)
		for e in emps:
			# a designation held only by hidden people (the MD, IT Team) is not on the board at all
			if e.user_id in hidden:
				continue
			b = bucket(e.designation)
			if e.user_id in enabled:
				b["employees"] += 1

	keys = {PENDING: "pending", IN_PROGRESS: "in_progress", AWAITING: "awaiting", COMPLETED: "completed"}
	for r in frappe.get_all(
		TASK,
		filters=_board_filters(user),
		fields=["designation", "status", "count(name) as n"],
		group_by="designation, status",
	):
		bucket(r.designation)[keys.get(r.status, "pending")] += r.n
	for r in frappe.get_all(
		TASK,
		filters=[*_board_filters(user), ["status", "in", UNDONE], ["due_date", "is", "set"], ["due_date", "<", today()]],
		fields=["designation", "count(name) as n"],
		group_by="designation",
	):
		bucket(r.designation)["overdue"] += r.n

	rows = list(stats.values())
	for r in rows:
		r["active"] = r["pending"] + r["in_progress"] + r["awaiting"]
	# an empty "no designation" bucket is noise
	rows = [r for r in rows if r["designation"] or r["active"] or r["completed"]]
	rows.sort(key=lambda r: (not r["designation"], -r["active"], r["designation"].lower()))
	out["designations"] = rows
	return out


def _enabled_users(users) -> set[str]:
	users = list({u for u in users if u})
	if not users:
		return set()
	return set(frappe.get_all("User", filters={"name": ["in", users], "enabled": 1}, pluck="name")) - {
		"Administrator",
		"Guest",
	}


def _designation_filter(designation: str | None) -> list:
	return ["designation", "=", designation] if designation else ["designation", "is", "not set"]


def designation_people(designation: str | None = None) -> dict:
	"""Everyone with a designation (management), each with their pending and today's task counts.

	A person is listed when they are an active employee with this designation and a login, or
	when they have tasks filed under it (e.g. their designation changed since). Counts only cover
	tasks filed under this designation, so they match the designation board and the task list.
	"""
	_require_management()
	user = frappe.session.user
	designation = designation or NO_DESIGNATION
	hidden = set(_hidden_assignees(user))
	now = today()

	stats: dict[str, dict] = {}

	def bucket(u):
		return stats.setdefault(
			u,
			{
				"user": u,
				"pending": 0,
				"in_progress": 0,
				"awaiting": 0,
				"overdue": 0,
				"today_total": 0,
				"today_done": 0,
				"completed": 0,
			},
		)

	departments: dict[str, str] = {}
	if designation and frappe.db.exists("DocType", "Employee"):
		for e in frappe.get_all(
			"Employee",
			filters={"status": "Active", "user_id": ["is", "set"], "designation": designation},
			fields=["user_id", "department"],
		):
			bucket(e.user_id)
			departments[e.user_id] = e.department or ""

	base = [*_board_filters(user), _designation_filter(designation)]
	keys = {PENDING: "pending", IN_PROGRESS: "in_progress", AWAITING: "awaiting", COMPLETED: "completed"}
	for r in frappe.get_all(
		TASK, filters=base, fields=["assigned_to", "status", "count(name) as n"], group_by="assigned_to, status"
	):
		bucket(r.assigned_to)[keys.get(r.status, "pending")] += r.n
	for r in frappe.get_all(
		TASK,
		filters=[*base, ["due_date", "=", now]],
		fields=["assigned_to", "status", "count(name) as n"],
		group_by="assigned_to, status",
	):
		bucket(r.assigned_to)["today_total"] += r.n
		if r.status == COMPLETED:
			bucket(r.assigned_to)["today_done"] += r.n
	for r in frappe.get_all(
		TASK,
		filters=[*base, ["status", "in", UNDONE], ["due_date", "is", "set"], ["due_date", "<", now]],
		fields=["assigned_to", "count(name) as n"],
		group_by="assigned_to",
	):
		bucket(r.assigned_to)["overdue"] += r.n

	enabled = _enabled_users(stats)
	phones = _phones(stats)
	display_names(stats)  # one query; full_name() then reads the cache
	photos = _photos(stats)
	rows = []
	for u, r in stats.items():
		if not u or u in hidden or u in ("Administrator", "Guest"):
			continue
		# a disabled account with nothing left to do is just noise
		r["active"] = r["pending"] + r["in_progress"] + r["awaiting"]
		if u not in enabled and not r["active"]:
			continue
		r["name"] = full_name(u)
		r["department"] = departments.get(u, "")
		r["phone"] = phones.get(u) if u != user else None
		r["photo"] = photos.get(u)
		# an employee with this designation (others are listed only for tasks filed here)
		r["employee"] = u in departments and u in enabled
		rows.append(r)
	rows.sort(key=lambda r: (-r["active"], -r["today_total"], (r["name"] or r["user"]).lower()))
	return {"designation": designation, "people": rows}


def list_tasks(
	scope: str = "mine",
	status: str = "active",
	designation: str | None = None,
	assigned_to: str | None = None,
	project: str | None = None,
) -> dict:
	user = frappe.session.user
	done = status == "completed"
	if scope == "project":
		return {"rows": _rows(_project_tasks(user, project, status), user), "counts": _counts(user)}
	filters = [["status", "=", COMPLETED] if done else ["status", "in", ACTIVE]]
	if scope == "mine":
		filters.append(["assigned_to", "=", user])
	elif scope == "given":
		filters += [["assigned_by", "=", user], ["assigned_to", "!=", user]]
	elif scope == "designation":
		_require_management()
		filters += _board_filters(user)
		filters.append(_designation_filter(designation))
		if assigned_to:
			filters.append(["assigned_to", "=", assigned_to])
	else:
		frappe.throw(_("Unknown list."))

	tasks = frappe.get_all(
		TASK,
		filters=filters,
		fields=FIELDS,
		order_by="completed_at desc" if done else "due_date is null, due_date asc, creation desc",
		limit_page_length=100 if done else 300,
	)
	return {"rows": _rows(tasks, user), "counts": _counts(user)}


def _project_tasks(user: str, project: str | None, status: str = "active") -> list:
	"""Tasks of one project that ``user`` may see (theirs; management: the whole board).

	``status``: "active" (default), "completed", "all" or one exact task status.
	"""
	if not project:
		frappe.throw(_("Choose a project."))
	if status == "completed":
		statuses = (COMPLETED,)
	elif status == "all":
		statuses = STATUSES
	elif status in STATUSES:
		statuses = (status,)
	else:
		statuses = ACTIVE
	done = statuses == (COMPLETED,)
	cond, params = visible_condition(user)
	params.update({"project": project, "statuses": statuses})
	order = "t.completed_at desc" if done else "t.due_date is null, t.due_date asc, t.creation desc"
	cols = ", ".join(f"t.`{f}`" for f in FIELDS)
	return frappe.db.sql(
		f"""select {cols} from `tabStaff Task` t
		where t.project = %(project)s and t.status in %(statuses)s and {cond}
		order by {order} limit 300""",
		params,
		as_dict=True,
	)


def people() -> list[dict]:
	"""People the caller may give a task to, with their designation (no contact details)."""
	if not permissions.is_management():
		frappe.throw(_("Only the management team can give tasks to others."), frappe.PermissionError)
	users = _givable_users(frappe.session.user)
	if not users:
		return []
	rows = named_users(users)
	designations = {}
	if frappe.db.exists("DocType", "Employee"):
		designations = dict(
			frappe.get_all(
				"Employee",
				filters={"user_id": ["in", [r.user for r in rows]], "status": "Active"},
				fields=["user_id", "designation"],
				as_list=True,
			)
		)
	for r in rows:
		r["designation"] = designations.get(r.user) or NO_DESIGNATION
	return rows


# ---------------------------------------------------------------------------- write
def _subject(text: str, title: str) -> str:
	title = " ".join(strip_html_tags(title).split())
	return f"{text}: {title}"[:240]


def _clean_title(title) -> str:
	title = (title or "").strip() if isinstance(title, str) else ""
	if not title:
		frappe.throw(_("Write what needs to be done."))
	if len(title) > MAX_TITLE:
		frappe.throw(_("Please keep it under {0} characters.").format(MAX_TITLE))
	return title


def _check_assignee(user: str, assigned_to: str):
	if assigned_to == user:
		return
	if not permissions.is_management(user):
		frappe.throw(_("Only the management team can give tasks to others."), frappe.PermissionError)
	if assigned_to not in _helpdesk_users() or not frappe.db.get_value("User", assigned_to, "enabled"):
		frappe.throw(_("This person doesn't use the helpdesk."))
	if assigned_to not in _givable_users(user):
		frappe.throw(_("Only the MD can give tasks to the MD."), frappe.PermissionError)


def _clean_deadline(due_date):
	if not due_date:
		frappe.throw(_("Set a deadline for the task."))
	return getdate(due_date)


def role_given_by(user: str) -> str:
	"""The giver's own level, for a task given to someone else: MD > Senior Manager > Manager."""
	ctx = permissions.get_context(user)
	if ctx.is_md or ctx.is_admin:
		return GIVEN_BY_MD
	if ctx.is_senior:
		return GIVEN_BY_SENIOR
	if ctx.is_manager:
		return GIVEN_BY_MANAGER
	return GIVEN_BY_SELF


def _clean_given_by(given_by, user: str, assigned_to: str) -> str:
	"""Who the task came from. Defaults to "Self" for your own task, else the giver's level."""
	given_by = (given_by or "").strip() if isinstance(given_by, str) else ""
	if not given_by:
		return GIVEN_BY_SELF if assigned_to == user else role_given_by(user)
	if given_by not in GIVEN_BY:
		frappe.throw(_("Choose who gave the task: Senior Manager, Manager, MD or Self."))
	if given_by == GIVEN_BY_SELF and assigned_to != user:
		frappe.throw(_("A task given to someone else can't be marked as their own (Self)."))
	return given_by


def giver_closes(assigned_by: str | None, assigned_to: str | None) -> bool:
	"""A task a manager or senior manager gives to someone else is closed by the giver, not by the
	worker. The MD's tasks and your own are completed directly."""
	if not assigned_by or assigned_by == assigned_to:
		return False
	return role_given_by(assigned_by) in (GIVEN_BY_SENIOR, GIVEN_BY_MANAGER)


def _insert(title: str, assigned_to: str, user: str, due_date, given_by: str, project: str | None = None):
	return frappe.get_doc(
		{
			"doctype": TASK,
			"title": title,
			"project": project,
			"status": PENDING,
			"assigned_to": assigned_to,
			"assigned_by": user,
			"given_by": given_by,
			"needs_closure": int(giver_closes(user, assigned_to)),
			"due_date": due_date,
		}
	).insert(ignore_permissions=True)


def add_task(
	title: str, assigned_to: str | None = None, due_date=None, given_by: str | None = None, project: str | None = None
) -> dict:
	user = frappe.session.user
	title = _clean_title(title)
	due_date = _clean_deadline(due_date)
	assigned_to = assigned_to or user
	_check_assignee(user, assigned_to)
	given_by = _clean_given_by(given_by, user, assigned_to)
	project = projects.clean_link(project)

	doc = _insert(title, assigned_to, user, due_date, given_by, project)
	if assigned_to != user:
		notify.notify(
			[assigned_to],
			_subject(_("{0} gave you a task").format(full_name(user)), doc.title),
			TASK,
			doc.name,
			"Task Assigned",
			f"task-assigned:{doc.name}",
		)
	return _rows([doc], user)[0]


def add_tasks(
	titles, assigned_to: str | None = None, due_date=None, given_by: str | None = None, project: str | None = None
) -> dict:
	"""Several tasks at once (pasted as a list). All or nothing; one notification for the lot."""
	user = frappe.session.user
	if isinstance(titles, str):
		titles = frappe.parse_json(titles)
	if not isinstance(titles, list) or not titles:
		frappe.throw(_("Write what needs to be done."))
	if len(titles) > MAX_BULK:
		frappe.throw(_("Please add at most {0} tasks at a time.").format(MAX_BULK))
	titles = [_clean_title(t) for t in titles]
	due_date = _clean_deadline(due_date)
	assigned_to = assigned_to or user
	_check_assignee(user, assigned_to)
	given_by = _clean_given_by(given_by, user, assigned_to)
	project = projects.clean_link(project)

	docs = [_insert(t, assigned_to, user, due_date, given_by, project) for t in titles]
	if assigned_to != user:
		if len(docs) == 1:
			text = _("{0} gave you a task").format(full_name(user))
		else:
			text = _("{0} gave you {1} tasks").format(full_name(user), len(docs))
		notify.notify(
			[assigned_to],
			_subject(text, docs[0].title),
			TASK,
			docs[0].name,
			"Task Assigned",
			f"task-assigned:{docs[0].name}",
		)
	return {"rows": _rows(docs, user)}


def _load(name: str):
	"""A task the current user can see; anything else looks missing."""
	t = frappe.db.get_value(TASK, name, FIELDS, as_dict=True)
	if not t or not _can_see(t, frappe.session.user):
		frappe.throw(_("Task not found."), frappe.DoesNotExistError)
	return t


def _can_close(t, user: str, is_md: bool | None = None) -> bool:
	"""Who completes a task: on a giver-closes task only the giver or the MD."""
	if is_md is None:
		is_md = permissions.is_md(user)
	return is_md or user == t.assigned_by or (not t.needs_closure and user == t.assigned_to)


def _can_update(t, user: str, is_md: bool | None = None) -> bool:
	if is_md is None:
		is_md = permissions.is_md(user)
	if is_md or user == t.assigned_by:
		return True
	if user != t.assigned_to:
		return False
	# once the giver has closed it, it is theirs to reopen
	return not (t.needs_closure and t.status == COMPLETED)


def set_status(name: str, status: str) -> dict:
	user = frappe.session.user
	t = _load(name)
	if status not in STATUSES:
		frappe.throw(_("Unknown status."))
	if not (permissions.is_md(user) or user in (t.assigned_to, t.assigned_by)):
		frappe.throw(
			_("Only the person working on this task or the one who gave it can update it."),
			frappe.PermissionError,
		)
	if not _can_update(t, user):
		frappe.throw(
			_("{0} has closed this task; only they can reopen it.").format(full_name(t.assigned_by)),
			frappe.PermissionError,
		)
	if status in (AWAITING, COMPLETED) and not _can_close(t, user):
		# the worker's "Done" on a task a manager gave: it waits for the manager to close it
		status = AWAITING
	elif status == AWAITING and not t.needs_closure:
		status = COMPLETED
	elif status == AWAITING:
		# the giver (or the MD) closes, or sends it back; it never waits on themselves
		frappe.throw(_("Close the task, or move it back to Pending or Working."))
	if t.status == status:
		return {"status": status}

	doc = frappe.get_doc(TASK, name)
	before = doc.status
	doc.status = status
	# tasks added before the deadline became mandatory can still be moved along
	doc.flags.ignore_mandatory = not doc.due_date
	doc.save(ignore_permissions=True)

	# tell the other side: the giver when work moves, the worker when the giver changes it
	if status == AWAITING:
		text = _("{0} finished a task. Please check and close it")
	elif status == COMPLETED and doc.needs_closure and user != t.assigned_to:
		text = _("{0} closed a task")
	elif before == AWAITING and status in UNDONE:
		text = _("{0} sent a task back to you")
	else:
		text = {
			PENDING: _("{0} moved a task back to pending"),
			IN_PROGRESS: _("{0} started a task"),
			COMPLETED: _("{0} completed a task"),
		}[status]
	notify.notify(
		[t.assigned_to, t.assigned_by],
		_subject(text.format(full_name(user)), doc.title),
		TASK,
		doc.name,
		"Task Status",
		f"task-status:{doc.name}:{status}:{now_datetime().strftime('%y%m%d%H%M%S')}",
	)
	return {"status": doc.status}


def remove(name: str) -> dict:
	user = frappe.session.user
	t = _load(name)
	if not (permissions.is_md(user) or user == t.assigned_by):
		frappe.throw(_("Only the person who gave this task can remove it."), frappe.PermissionError)
	# its notifications point at the task; they go with it
	frappe.db.delete("Helpdesk Notification", {"reference_doctype": TASK, "reference_name": name})
	frappe.db.delete("Notification Log", {"document_type": TASK, "document_name": name})
	frappe.delete_doc(TASK, name, ignore_permissions=True, delete_permanently=True)
	return {"removed": name}
