"""Suggestion board: submit, vote, comment, review.

Access rules (staff have no DocType permission; everything goes through here):

* management (Manager / Senior Manager / MD) see every suggestion and who wrote it;
* staff see their own suggestions, plus published ones: visibility is not "Management Only"
  and management has not hidden it;
* for "Anonymous to Other Staff", the author's identity is removed from every response sent
  to anyone except the author and management (author name, comments by the author, history);
* comments form a chat (text, photos, a voice note); management can close a suggestion and its
  author can reopen it;
* one vote per person per suggestion (unique index), only on published, open suggestions,
  never on your own unless Helpdesk Settings allows it.
"""

import frappe
from frappe import _
from frappe.utils import add_months, cint, get_first_day, getdate, now_datetime

from bbhelp_desk import permissions
from bbhelp_desk.constants import HELPDESK_ROLES
from bbhelp_desk.services import files, notify, projects
from bbhelp_desk.utils import employee_for_user, full_name

DT = "Staff Suggestion"
CATEGORIES = (
	"Teaching Improvement",
	"Classroom Facilities",
	"Student Management",
	"Staff Welfare",
	"Technology",
	"Administration",
	"Infrastructure",
	"Other",
)
ALL_STAFF, MANAGEMENT_ONLY, ANONYMOUS = "All Staff", "Management Only", "Anonymous to Other Staff"
VISIBILITIES = (ALL_STAFF, MANAGEMENT_ONLY, ANONYMOUS)
STATUSES = ("Submitted", "Under Review", "Approved", "In Progress", "Implemented", "Rejected", "Closed")
VOTABLE = ("Submitted", "Under Review", "Approved", "In Progress")
# Home-screen idea tiles; also accepted as ``status`` by the list filter.
STATUS_GROUPS = {
	"new": ("Submitted", "Under Review"),
	"selected": ("Approved", "In Progress"),
	"rejected": ("Rejected",),
	"used": ("Implemented",),
}
MAX_PHOTOS = 4
MAX_DOCUMENTS = 5
MAX_TEXT = 5000

FIELDS = [
	"name",
	"title",
	"description",
	"category",
	"status",
	"visibility",
	"department",
	"hidden",
	"project",
	"submitted_by",
	"employee_name",
	"designation",
	"vote_count",
	"comment_count",
	"management_response",
	"responded_at",
	"implemented_on",
	"creation",
]


# ---------------------------------------------------------------------------- access
def require_helpdesk_user():
	user = frappe.session.user
	if user == "Guest":
		raise frappe.PermissionError
	if user != "Administrator" and not set(frappe.get_roles(user)) & set(HELPDESK_ROLES):
		frappe.throw(_("You don't have access to BB Helpdesk."), frappe.PermissionError)


def is_published(s) -> bool:
	return s.get("visibility") != MANAGEMENT_ONLY and not cint(s.get("hidden"))


def can_view(s, user=None) -> bool:
	user = user or frappe.session.user
	return permissions.is_management(user) or s.get("submitted_by") == user or is_published(s)


def _identity_hidden(s, user, manages) -> bool:
	return s.get("visibility") == ANONYMOUS and not manages and s.get("submitted_by") != user


def _load(name):
	s = frappe.db.get_value(DT, name, FIELDS, as_dict=True)
	if not s or not can_view(s):
		frappe.throw(_("This suggestion isn't available."), frappe.DoesNotExistError)
	return s


def get_access(name):
	"""Raise unless the signed-in person may see this suggestion (used by the file endpoint)."""
	require_helpdesk_user()
	return _load(name)


def _allow_self_vote() -> bool:
	return bool(frappe.db.get_single_value("Helpdesk Settings", "allow_self_vote"))


def _vote_block_reason(s, user) -> str | None:
	if not is_published(s):
		return _("Voting is only open on suggestions shared with staff.")
	if s.status not in VOTABLE:
		return _("Voting is closed for this suggestion.")
	if s.submitted_by == user and not _allow_self_vote():
		return _("You can't vote on your own suggestion.")
	return None


def _public(s, user, manages, my_votes: set) -> dict:
	hide = _identity_hidden(s, user, manages)
	row = {
		"name": s.name,
		"title": s.title,
		"excerpt": (s.description or "")[:220],
		"category": s.category,
		"status": s.status,
		"visibility": s.visibility,
		"department": s.department,
		"project": s.project or None,
		"project_name": projects.labels([s.project]).get(s.project) if s.project else None,
		"vote_count": cint(s.vote_count),
		"comment_count": cint(s.comment_count),
		"creation": s.creation,
		"author": {"name": _("Anonymous"), "anonymous": True}
		if hide
		else {"name": s.employee_name or full_name(s.submitted_by), "designation": s.designation, "anonymous": False},
		"mine": s.submitted_by == user,
		"voted": s.name in my_votes,
		"can_vote": _vote_block_reason(s, user) is None,
		"has_response": bool(s.management_response),
	}
	if manages:
		row["hidden"] = cint(s.hidden)
	return row


# ---------------------------------------------------------------------------- create
def create(values: dict, attachments=None) -> dict:
	require_helpdesk_user()
	user = frappe.session.user
	title = (values.get("title") or "").strip()
	description = (values.get("description") or "").strip()
	if not title:
		frappe.throw(_("Give your suggestion a title."))
	if len(title) > 140:
		frappe.throw(_("Keep the title under 140 characters."))
	if not description:
		frappe.throw(_("Describe your suggestion."))
	if len(description) > MAX_TEXT:
		frappe.throw(_("Please keep the description under {0} characters.").format(MAX_TEXT))
	# the form no longer asks for a category; management can still filter on it
	category = values.get("category") or "Other"
	if category not in CATEGORIES:
		frappe.throw(_("Choose a category."))
	visibility = values.get("visibility") or ALL_STAFF
	# "Anonymous to Other Staff" is no longer offered for new ideas (older ones keep it)
	if visibility not in (ALL_STAFF, MANAGEMENT_ONLY):
		frappe.throw(_("Choose who can see this suggestion."))

	project = projects.clean_link(values.get("project"))
	emp = employee_for_user(user)
	rows = files.claim_staged(attachments, max_photos=MAX_PHOTOS, max_voice=1, max_documents=MAX_DOCUMENTS)
	doc = frappe.get_doc(
		{
			"doctype": DT,
			"title": title,
			"description": description,
			"category": category,
			"visibility": visibility,
			"project": project,
			"department": emp.department if emp else None,  # always the author's own; not user-editable
			"status": "Submitted",
			"submitted_by": user,
			"employee": emp.name if emp else None,
			"employee_name": emp.employee_name if emp else full_name(user),
			"designation": emp.designation if emp else None,
			"attachments": rows,
		}
	)
	doc.flags.via_service = True
	doc.insert(ignore_permissions=True)
	files.attach_files(rows, DT, doc.name)
	_history(doc.name, "Created", to_status="Submitted")
	notify.notify(
		notify.management_users(),
		_("{0} shared a new idea: {1}").format(doc.employee_name, title),
		DT,
		doc.name,
		"Suggestion Created",
		f"sug-new:{doc.name}",
	)
	return {"name": doc.name}


def _history(name, event, from_status=None, to_status=None, remarks=None):
	user = frappe.session.user
	h = frappe.get_doc(
		{
			"doctype": "Suggestion Status History",
			"suggestion": name,
			"event": event,
			"from_status": from_status,
			"to_status": to_status,
			"remarks": remarks,
			"changed_by": user,
			"changed_by_name": full_name(user),
			"changed_on": now_datetime(),
		}
	)
	h.flags.via_service = True
	h.insert(ignore_permissions=True)
	return h


# ---------------------------------------------------------------------------- list
def list_suggestions(
	sort: str = "newest",
	scope: str = "all",
	status: str | None = None,
	category: str | None = None,
	department: str | None = None,
	search: str | None = None,
	date_from: str | None = None,
	date_to: str | None = None,
	start: int = 0,
	page_length: int = 20,
	project: str | None = None,
) -> dict:
	require_helpdesk_user()
	user = frappe.session.user
	manages = permissions.is_management(user)
	where, params = _where(user, manages, scope, status, category, department, search, date_from, date_to, project)
	order = "s.vote_count desc, s.creation desc" if sort == "votes" else "s.creation desc"
	page_length = max(1, min(cint(page_length) or 20, 50))
	start = max(0, cint(start))
	cols = ", ".join(f"s.`{f}`" for f in FIELDS)
	rows = frappe.db.sql(
		f"select {cols} from `tabStaff Suggestion` s where {where} order by {order} limit %(start)s, %(len)s",
		{**params, "start": start, "len": page_length},
		as_dict=True,
	)
	total = frappe.db.sql(f"select count(*) from `tabStaff Suggestion` s where {where}", params)[0][0]
	mine = _my_votes([r.name for r in rows], user)
	projects.labels(r.project for r in rows)  # one query; _public then reads the cache
	return {
		"rows": [_public(r, user, manages, mine) for r in rows],
		"total": total,
		"start": start,
		"page_length": page_length,
	}


def idea_counts(user: str) -> dict:
	"""Counts per STATUS_GROUPS key over the ideas this user may see on the board."""
	where, params = _where(user, permissions.is_management(user))
	by_status = dict(
		frappe.db.sql(f"select s.status, count(*) from `tabStaff Suggestion` s where {where} group by s.status", params)
	)
	return {k: sum(by_status.get(st, 0) for st in sts) for k, sts in STATUS_GROUPS.items()}


def _where(
	user,
	manages,
	scope="all",
	status=None,
	category=None,
	department=None,
	search=None,
	date_from=None,
	date_to=None,
	project=None,
):
	parts, params = [], {"me": user, "mo": MANAGEMENT_ONLY}
	if not manages:
		parts.append("(s.submitted_by = %(me)s or (s.visibility != %(mo)s and s.hidden = 0))")
	if scope == "mine":
		parts.append("s.submitted_by = %(me)s")
	elif scope == "open":
		parts.append("s.status in %(votable)s")
		params["votable"] = VOTABLE
	if status in STATUSES:
		parts.append("s.status = %(status)s")
		params["status"] = status
	elif status in STATUS_GROUPS:
		parts.append("s.status in %(status_group)s")
		params["status_group"] = STATUS_GROUPS[status]
	if category in CATEGORIES:
		parts.append("s.category = %(category)s")
		params["category"] = category
	if department:
		parts.append("s.department = %(department)s")
		params["department"] = department
	if project:
		parts.append("s.project = %(project)s")
		params["project"] = project
	if date_from:
		parts.append("s.creation >= %(date_from)s")
		params["date_from"] = getdate(date_from)
	if date_to:
		parts.append("s.creation < date_add(%(date_to)s, interval 1 day)")
		params["date_to"] = getdate(date_to)
	search = (search or "").strip()
	if search:
		params["q"] = f"%{search}%"
		parts.append("(s.title like %(q)s or s.description like %(q)s or s.name like %(q)s)")
	return (" and ".join(parts) or "1=1"), params


def _my_votes(names, user) -> set:
	if not names:
		return set()
	return set(frappe.get_all("Suggestion Vote", filters={"suggestion": ["in", names], "user": user}, pluck="suggestion"))


# ---------------------------------------------------------------------------- detail
def file_url(doctype, name, url) -> str:
	from urllib.parse import urlencode

	return "/api/method/bbhelp_desk.api.files.get?" + urlencode({"doctype": doctype, "name": name, "url": url})


def get(name: str) -> dict:
	require_helpdesk_user()
	user = frappe.session.user
	manages = permissions.is_management(user)
	s = _load(name)
	data = _public(s, user, manages, _my_votes([name], user))
	data["description"] = s.description
	hide = _identity_hidden(s, user, manages)

	data["attachments"] = [
		{"attachment_type": a.attachment_type, "file_url": file_url(DT, name, a.file_url), "duration": a.duration}
		for a in frappe.get_all(
			"Helpdesk Attachment",
			filters={"parenttype": DT, "parent": name},
			fields=["attachment_type", "file_url", "duration"],
			order_by="idx asc",
		)
	]
	comments = frappe.get_all(
		"Suggestion Comment",
		filters={"suggestion": name},
		fields=["name", "content", "is_management", "commented_by", "commented_by_name", "creation"],
		order_by="creation asc",
	)
	comment_files: dict[str, list] = {}
	if comments:
		for a in frappe.get_all(
			"Helpdesk Attachment",
			filters={"parenttype": "Suggestion Comment", "parent": ["in", [c.name for c in comments]]},
			fields=["parent", "attachment_type", "file_url", "duration"],
			order_by="idx asc",
		):
			comment_files.setdefault(a.parent, []).append(
				{
					"attachment_type": a.attachment_type,
					"file_url": file_url("Suggestion Comment", a.parent, a.file_url),
					"duration": a.duration,
				}
			)
	for c in comments:
		by_author = c.commented_by == s.submitted_by
		c["by_author"] = by_author
		c["mine"] = c.commented_by == user
		c["attachments"] = comment_files.get(c.name, [])
		if hide and by_author:
			c["commented_by_name"] = _("Anonymous (author)")
		c.pop("commented_by")
	data["comments"] = comments

	history = frappe.get_all(
		"Suggestion Status History",
		filters={"suggestion": name},
		fields=["event", "from_status", "to_status", "remarks", "changed_by", "changed_by_name", "changed_on"],
		order_by="changed_on asc, creation asc",
	)
	for h in history:
		if hide and h.changed_by == s.submitted_by:
			h["changed_by_name"] = _("Anonymous")
		h.pop("changed_by")
		if not manages and h.event in ("Hidden", "Shown"):
			h["remarks"] = None
	data["history"] = [h for h in history if manages or h.event not in ("Hidden", "Shown")]
	data["response"] = (
		{"content": s.management_response, "at": s.responded_at} if s.management_response else None
	)
	data["implemented"] = s.status == "Implemented"
	data["vote_block_reason"] = _vote_block_reason(s, user)
	data["can_manage"] = manages
	data["can_comment"] = s.status != "Closed" or manages
	data["can_reopen"] = s.status == "Closed" and s.submitted_by == user
	data["can_set_project"] = projects.can_link_suggestion(s, user)
	if manages:
		data["author"] = {
			"name": s.employee_name or full_name(s.submitted_by),
			"designation": s.designation,
			"anonymous": s.visibility == ANONYMOUS,
		}
	return data


# ---------------------------------------------------------------------------- votes
def _lock(name):
	frappe.db.sql("select name from `tabStaff Suggestion` where name = %s for update", name)


def _recount(name) -> int:
	n = frappe.db.count("Suggestion Vote", {"suggestion": name})
	frappe.db.set_value(DT, name, "vote_count", n, update_modified=False)
	return n


def vote(name: str) -> dict:
	require_helpdesk_user()
	user = frappe.session.user
	s = _load(name)
	reason = _vote_block_reason(s, user)
	if reason:
		frappe.throw(reason)
	_lock(name)
	if not frappe.db.exists("Suggestion Vote", {"suggestion": name, "user": user}):
		emp = employee_for_user(user)
		v = frappe.get_doc(
			{
				"doctype": "Suggestion Vote",
				"suggestion": name,
				"user": user,
				"employee": emp.name if emp else None,
				"voted_on": now_datetime(),
			}
		)
		v.flags.via_service = True
		try:
			v.insert(ignore_permissions=True)
		except (frappe.UniqueValidationError, frappe.DuplicateEntryError):
			frappe.clear_messages()  # a parallel request already voted: same outcome
	return {"voted": True, "vote_count": _recount(name)}


def unvote(name: str) -> dict:
	require_helpdesk_user()
	user = frappe.session.user
	s = _load(name)
	if s.status not in VOTABLE:
		frappe.throw(_("Voting is closed for this suggestion."))
	_lock(name)
	frappe.db.delete("Suggestion Vote", {"suggestion": name, "user": user})
	return {"voted": False, "vote_count": _recount(name)}


# ---------------------------------------------------------------------------- comments
def comment(name: str, content: str | None = None, attachments=None) -> dict:
	require_helpdesk_user()
	user = frappe.session.user
	s = _load(name)
	content = (content or "").strip()
	if len(content) > 2000:
		frappe.throw(_("Please keep comments under 2000 characters."))
	if s.status == "Closed" and not permissions.is_management(user):
		frappe.throw(_("This suggestion is closed."))
	manages = permissions.is_management(user)
	rows = files.claim_staged(attachments, max_photos=MAX_PHOTOS, max_voice=1)
	if not content and not rows:
		frappe.throw(_("Write a message, or add a photo or voice note."))
	c = frappe.get_doc(
		{
			"doctype": "Suggestion Comment",
			"suggestion": name,
			"content": content or None,
			"is_management": 1 if manages else 0,
			"commented_by": user,
			"commented_by_name": full_name(user),
			"attachments": rows,
		}
	)
	c.flags.via_service = True
	c.insert(ignore_permissions=True)
	files.attach_files(rows, "Suggestion Comment", c.name)
	frappe.db.set_value(
		DT, name, "comment_count", frappe.db.count("Suggestion Comment", {"suggestion": name}), update_modified=False
	)
	if s.submitted_by == user:
		# the author answered: tell management who took part, or all of management if nobody has yet
		notify.notify(
			_management_participants(name) or notify.management_users(),
			_("New comment on the idea: {0}").format(s.title),
			DT,
			name,
			"Suggestion Comment",
			f"sug-comment:{c.name}",
		)
	elif manages:
		notify.notify(
			[s.submitted_by],
			_("Management replied to your suggestion: {0}").format(s.title),
			DT,
			name,
			"Suggestion Response",
			f"sug-comment:{c.name}",
		)
	else:
		notify.notify(
			[s.submitted_by],
			_("{0} commented on your idea: {1}").format(full_name(user), s.title),
			DT,
			name,
			"Suggestion Comment",
			f"sug-comment:{c.name}",
		)
	return {"name": c.name}


def _management_participants(name) -> list[str]:
	"""Management users who already replied to or changed the status of this suggestion."""
	users = set(
		frappe.get_all("Suggestion Comment", filters={"suggestion": name, "is_management": 1}, pluck="commented_by")
	)
	users.update(frappe.get_all("Suggestion Status History", filters={"suggestion": name}, pluck="changed_by"))
	users.add(frappe.db.get_value(DT, name, "responded_by"))
	return [u for u in users if u and permissions.is_management(u)]


# ---------------------------------------------------------------------------- management
def _require_management():
	if not permissions.is_management():
		frappe.throw(_("Only the management team can do this."), frappe.PermissionError)


def update_status(name: str, status: str, remarks: str | None = None) -> dict:
	require_helpdesk_user()
	_require_management()
	s = _load(name)
	if status not in STATUSES:
		frappe.throw(_("Choose a status."))
	remarks = (remarks or "").strip() or None
	if remarks and len(remarks) > 2000:
		frappe.throw(_("Please keep remarks under 2000 characters."))
	if status == "Rejected" and not remarks:
		frappe.throw(_("Please give a reason when rejecting a suggestion."))
	if status == s.status and not remarks:
		frappe.throw(_("Nothing changed."))

	_lock(name)
	doc = frappe.get_doc(DT, name)
	now = now_datetime()
	old = doc.status
	doc.status = status
	if status != old:
		doc.status_changed_on = now
	if status == "Implemented" and not doc.implemented_on:
		doc.implemented_on = now
	if remarks:
		doc.management_response = remarks
		doc.responded_by = frappe.session.user
		doc.responded_at = now
	doc.flags.via_service = True
	doc.save(ignore_permissions=True)
	h = _history(name, "Status Change" if status != old else "Response", old if status != old else None, status, remarks)

	if status != old:
		subject = {
			"Approved": _("Your suggestion was approved: {0}"),
			"Rejected": _("Your suggestion was not taken forward: {0}"),
			"Implemented": _("Your idea has been implemented! {0}"),
		}.get(status, _("Your suggestion is now {1}: {0}")).format(doc.title, _(status))
		notify.notify([doc.submitted_by], subject, DT, name, f"Suggestion {status}", f"sug:{h.name}")
	elif remarks:
		notify.notify(
			[doc.submitted_by],
			_("Management responded to your suggestion: {0}").format(doc.title),
			DT,
			name,
			"Suggestion Response",
			f"sug:{h.name}",
		)
	return {"status": doc.status}


def reopen(name: str, reason: str) -> dict:
	"""The author reopens a closed suggestion: Closed -> Under Review."""
	require_helpdesk_user()
	user = frappe.session.user
	s = _load(name)
	if s.submitted_by != user:
		frappe.throw(_("Only the person who shared this idea can reopen it."), frappe.PermissionError)
	if s.status != "Closed":
		frappe.throw(_("Only a closed suggestion can be reopened."))
	reason = (reason or "").strip()
	if not reason:
		frappe.throw(_("Tell the team why you are reopening it."))
	if len(reason) > 2000:
		frappe.throw(_("Please keep it under 2000 characters."))

	_lock(name)
	doc = frappe.get_doc(DT, name)
	doc.status = "Under Review"
	doc.status_changed_on = now_datetime()
	doc.flags.via_service = True
	doc.save(ignore_permissions=True)
	closed_by = frappe.get_all(
		"Suggestion Status History",
		filters={"suggestion": name, "to_status": "Closed"},
		pluck="changed_by",
		order_by="changed_on desc",
		limit=1,
	)
	h = _history(name, "Status Change", "Closed", "Under Review", reason)
	notify.notify(
		closed_by or [doc.responded_by],
		_("A suggestion was reopened: {0}").format(doc.title),
		DT,
		name,
		"Suggestion Reopened",
		f"sug:{h.name}",
	)
	return {"status": doc.status}


def set_hidden(name: str, hidden: int, reason: str | None = None) -> dict:
	require_helpdesk_user()
	_require_management()
	_load(name)
	hidden = 1 if cint(hidden) else 0
	frappe.db.set_value(DT, name, "hidden", hidden)
	_history(name, "Hidden" if hidden else "Shown", remarks=(reason or "").strip() or None)
	return {"hidden": hidden}


# ---------------------------------------------------------------------------- dashboard
def dashboard(category=None, department=None, status=None, date_from=None, date_to=None) -> dict:
	require_helpdesk_user()
	_require_management()
	where, params = _where(frappe.session.user, True, "all", status, category, department, None, date_from, date_to)
	q = lambda sql: frappe.db.sql(sql.replace("{where}", where), params, as_dict=True)  # noqa: E731

	by_status = {r.status: r.n for r in q("select s.status, count(*) n from `tabStaff Suggestion` s where {where} group by s.status")}
	total = sum(by_status.values())
	by_category = q(
		"select s.category label, count(*) n from `tabStaff Suggestion` s where {where} group by s.category order by n desc"
	)
	by_department = q(
		"select ifnull(s.department, 'Not set') label, count(*) n from `tabStaff Suggestion` s where {where} "
		"group by s.department order by n desc limit 12"
	)
	since = get_first_day(add_months(getdate(), -11))
	months = {
		r.ym: r
		for r in frappe.db.sql(
			f"""select date_format(s.creation, '%%Y-%%m') ym, count(*) n, sum(s.status = 'Implemented') implemented
			from `tabStaff Suggestion` s where {where} and s.creation >= %(since)s group by ym""",
			{**params, "since": since},
			as_dict=True,
		)
	}
	monthly = []
	for i in range(12):
		ym = add_months(since, i).strftime("%Y-%m")
		r = months.get(ym)
		monthly.append({"month": ym, "n": cint(r.n) if r else 0, "implemented": cint(r.implemented) if r else 0})

	top = frappe.db.sql(
		f"select {', '.join('s.`' + f + '`' for f in FIELDS)} from `tabStaff Suggestion` s "
		f"where {where} and s.status in %(open)s order by s.creation desc limit 5",
		{**params, "open": VOTABLE},
		as_dict=True,
	)
	user = frappe.session.user
	implemented = by_status.get("Implemented", 0)
	return {
		"total": total,
		"by_status": {st: by_status.get(st, 0) for st in STATUSES},
		"implementation_rate": round(implemented * 100 / total, 1) if total else 0,
		"by_category": by_category,
		"by_department": by_department,
		"monthly": monthly,
		"top": [_public(r, user, True, set()) for r in top],
	}
