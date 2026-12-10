"""Issue workflow actions: accept, assign, submit a solution, close, review an idea, confirm,
reopen, rate.

Who may do what (always checked here, never trusted from the client):

* management actions (accept, assign, solution, idea review) need management access to the
  issue: ``permissions.can_read_issue(..., management_only=True)``. MD Only issues therefore
  stay with the MD;
* confirm / reopen / rate are for the person who reported the issue only. Management can close
  an issue straight from the chat; the reporter can then reopen it (or rate how it went).

The controller (helpdesk_issue.py) still validates every status move against
``constants.TRANSITIONS``; ``flags.via_service`` lets these functions write workflow fields.
"""

import frappe
from frappe import _
from frappe.utils import cint, now_datetime

from bbhelp_desk import permissions
from bbhelp_desk.constants import HELPDESK_ROLES, ISSUE, ROLE_MD, Priority, ReviewStatus, Status, Visibility
from bbhelp_desk.services import files, notify
from bbhelp_desk.services.issues import COMMENT_MAX_PHOTOS, record_history
from bbhelp_desk.utils import full_name, seconds_between

REVIEW_STATUSES = (
	ReviewStatus.PENDING,
	ReviewStatus.REVIEWED,
	ReviewStatus.PLANNED,
	ReviewStatus.IMPLEMENTED,
	ReviewStatus.NOT_PLANNED,
)
MAX_NOTE = 2000


# ---------------------------------------------------------------------------- helpers
def _load(name: str):
	doc = frappe.get_doc(ISSUE, name, for_update=True)
	doc.check_permission("read")  # a missing and a forbidden issue look the same
	return doc


def _require_management(doc):
	if not permissions.can_read_issue(doc, management_only=True):
		frappe.throw(_("Only the management team can do this."), frappe.PermissionError)


def _require_reporter(doc):
	if doc.raised_by != frappe.session.user:
		frappe.throw(_("Only the person who reported this can do that."), frappe.PermissionError)


def _require_status(doc, allowed, message):
	if doc.status not in allowed:
		frappe.throw(message)


def _note(text, required=False, label="a note"):
	text = (text or "").strip()
	if required and not text:
		frappe.throw(_("Please add {0}.").format(_(label)))
	if len(text) > MAX_NOTE:
		frappe.throw(_("Please keep it under {0} characters.").format(MAX_NOTE))
	return text or None


def _acknowledge(doc, now):
	"""The first management response stops the acknowledgement clock (and urgent escalation)."""
	if not doc.acknowledged_at:
		doc.acknowledged_at = now
		doc.first_response_time = seconds_between(doc.creation, now)


def _save(doc):
	doc.flags.via_service = True
	doc.save(ignore_permissions=True)


def _move(doc, new_status, remarks=None):
	old = doc.status
	doc.status = new_status
	_save(doc)
	record_history(doc.name, "Status Change", old, new_status, remarks)


def _assign(doc, user, now, note=None):
	"""Point the issue at ``user`` and keep the assignment log (one active row)."""
	for row in frappe.get_all("Helpdesk Assignment", filters={"issue": doc.name, "is_active": 1}, pluck="name"):
		log = frappe.get_doc("Helpdesk Assignment", row)
		log.is_active = 0
		log.unassigned_on = now
		log.flags.via_service = True
		log.save(ignore_permissions=True)

	doc.assigned_to = user
	doc.assigned_to_name = full_name(user)
	doc.assigned_by = frappe.session.user
	doc.assigned_at = now
	log = frappe.get_doc(
		{
			"doctype": "Helpdesk Assignment",
			"issue": doc.name,
			"assigned_to": user,
			"assigned_to_name": doc.assigned_to_name,
			"assigned_by": frappe.session.user,
			"assigned_on": now,
			"is_active": 1,
			"note": note,
		}
	)
	log.flags.via_service = True
	log.insert(ignore_permissions=True)


def assignable_users(doc) -> list[dict]:
	"""Helpdesk users the current user may hand ``doc`` to.

	MD Only issues go to MDs only; Software Developer issues to MDs and developers. Otherwise the MD can assign to every employee with a
	helpdesk role; managers and senior managers to everyone except the MD. Being assigned
	is what lets a staff member open the issue (see permissions.can_read_issue).
	"""
	roles = [ROLE_MD] if doc.visibility == Visibility.MD_ONLY else list(HELPDESK_ROLES)
	users = set(
		frappe.get_all("Has Role", filters={"role": ["in", roles], "parenttype": "User"}, pluck="parent")
	)
	if doc.visibility == Visibility.DEVELOPER:
		# the MD and the Software Developers only
		mds = set(frappe.get_all("Has Role", filters={"role": ROLE_MD, "parenttype": "User"}, pluck="parent"))
		users = (users & mds) | permissions.developer_users()
	if not permissions.is_md():
		users -= set(frappe.get_all("Has Role", filters={"role": ROLE_MD, "parenttype": "User"}, pluck="parent"))
	users -= {"Administrator", "Guest"}
	if not users:
		return []
	return frappe.get_all(
		"User",
		filters=[["name", "in", list(users)], ["enabled", "=", 1]],
		fields=["name as user", "full_name as name"],
		order_by="full_name asc",
	)


# ---------------------------------------------------------------------------- what can I do?
def available_actions(doc) -> list[str]:
	"""Actions the current user may take on ``doc`` (drives the buttons; each is re-checked)."""
	actions = []
	user = frappe.session.user
	manages = permissions.can_read_issue(doc, user, management_only=True)
	status = doc.status
	if manages:
		if status in (Status.RECEIVED, Status.REOPENED):
			actions.append("accept")
		if status != Status.RESOLVED:
			actions += ["assign", "close"] if permissions.is_management(user) else ["close"]
		if status in (Status.RECEIVED, Status.IN_PROGRESS, Status.REOPENED):
			actions.append("solution")
		if doc.priority == Priority.IDEA:
			actions.append("review")
			if status in (Status.RECEIVED, Status.IN_PROGRESS):
				actions.append("close_idea")
	if doc.raised_by == user:
		if status == Status.SOLUTION_SUBMITTED:
			actions += ["confirm", "reopen"]
		elif status == Status.RESOLVED:
			actions.append("reopen")
			if not _has_feedback(doc):
				actions.append("rate")
	return actions


def _has_feedback(doc) -> bool:
	return bool(frappe.db.exists("Helpdesk Feedback", {"issue": doc.name, "cycle": cint(doc.reopen_count) + 1}))


# ---------------------------------------------------------------------------- management actions
def accept(name: str, note: str | None = None) -> dict:
	"""Take ownership and start work: Received/Reopened -> In Progress."""
	doc = _load(name)
	_require_management(doc)
	_require_status(doc, (Status.RECEIVED, Status.REOPENED), _("This issue has already been picked up."))
	note = _note(note)

	now = now_datetime()
	user = frappe.session.user
	doc.accepted_by = user
	doc.accepted_at = now
	_acknowledge(doc, now)
	if doc.assigned_to != user:
		_assign(doc, user, now, note)
	_move(doc, Status.IN_PROGRESS, note)
	notify.notify(
		[doc.raised_by],
		_("{0} is working on {1}").format(full_name(user), doc.name),
		ISSUE,
		doc.name,
		"Issue Accepted",
		f"accept:{doc.name}:{cint(doc.reopen_count)}",
	)
	return {"status": doc.status}


def assign(name: str, user: str, note: str | None = None) -> dict:
	doc = _load(name)
	_require_management(doc)
	if not permissions.is_management():
		frappe.throw(_("Only the management team can assign issues."), frappe.PermissionError)
	if doc.status == Status.RESOLVED:
		frappe.throw(_("This issue is already resolved."))
	if not any(u.user == user for u in assignable_users(doc)):
		frappe.throw(_("This person cannot handle this issue."), frappe.PermissionError)
	if doc.assigned_to == user:
		frappe.throw(_("{0} is already handling this issue.").format(full_name(user)))
	note = _note(note)

	now = now_datetime()
	_acknowledge(doc, now)
	_assign(doc, user, now, note)
	_save(doc)
	remarks = _("Assigned to {0}").format(doc.assigned_to_name) + (f": {note}" if note else "")
	h = record_history(doc.name, "Assignment", remarks=remarks)
	notify.notify(
		[user],
		_("{0} assigned {1} to you: {2}").format(full_name(frappe.session.user), doc.name, doc.subject)[:240],
		ISSUE,
		doc.name,
		"Issue Assigned",
		f"assign:{h.name}",
	)
	notify.notify(
		[doc.raised_by],
		_("{0} is now handling {1}").format(doc.assigned_to_name, doc.name),
		ISSUE,
		doc.name,
		"Issue Assigned",
		f"assign:{h.name}",
	)
	return {"assigned_to": {"user": user, "name": doc.assigned_to_name}}


def submit_solution(name: str, content: str | None, attachments=None) -> dict:
	"""Post the solution; the reporter then confirms it or reopens the issue."""
	doc = _load(name)
	_require_management(doc)
	_require_status(
		doc,
		(Status.RECEIVED, Status.IN_PROGRESS, Status.REOPENED),
		_("A solution can't be submitted while the issue is {0}.").format(_(doc.status)),
	)
	content = _note(content)
	rows = files.claim_staged(attachments, max_photos=COMMENT_MAX_PHOTOS, max_voice=1)
	if not content and not rows:
		frappe.throw(_("Describe the solution, or add a photo or voice note."))

	comment = frappe.get_doc(
		{"doctype": "Helpdesk Comment", "issue": doc.name, "comment_type": "Solution", "content": content, "attachments": rows}
	)
	comment.insert(ignore_permissions=True)  # the comment controller re-checks management access
	files.attach_files(rows, "Helpdesk Comment", comment.name)

	now = now_datetime()
	user = frappe.session.user
	_acknowledge(doc, now)
	if not doc.accepted_by:
		doc.accepted_by, doc.accepted_at = user, now
	if not doc.assigned_to:
		_assign(doc, user, now)
	doc.current_solution = comment.name
	doc.solution_by = user
	doc.solution_submitted_at = now
	_move(doc, Status.SOLUTION_SUBMITTED)
	notify.notify(
		[doc.raised_by],
		_("A solution is ready for {0}. Please tell us if it worked.").format(doc.name),
		ISSUE,
		doc.name,
		"Solution Submitted",
		f"solution:{comment.name}",
	)
	return {"status": doc.status}


def close(name: str, note: str | None = None) -> dict:
	"""Management closes the issue from the chat: any open state -> Resolved.

	No confirmation step: the reporter is told and can reopen it if the problem is not fixed.
	"""
	doc = _load(name)
	_require_management(doc)
	if doc.status == Status.RESOLVED:
		frappe.throw(_("This issue is already closed."))
	note = _note(note)

	now = now_datetime()
	user = frappe.session.user
	_acknowledge(doc, now)
	if not doc.accepted_by:
		doc.accepted_by, doc.accepted_at = user, now
	if not doc.assigned_to:
		_assign(doc, user, now)
	doc.resolved_at = now
	doc.resolution_time = seconds_between(doc.creation, now)
	doc.flags.direct_close = True
	_move(doc, Status.RESOLVED, note)
	notify.notify(
		[doc.raised_by],
		_("{0} was closed by {1}. Not fixed? You can reopen it.").format(doc.name, full_name(user)),
		ISSUE,
		doc.name,
		"Issue Closed",
		f"close:{doc.name}:{cint(doc.reopen_count)}",
	)
	return {"status": doc.status}


def review_idea(name: str, review_status: str, notes: str | None = None, close: int = 0) -> dict:
	"""Record the weekly-review outcome of an idea; optionally close it (no confirmation needed)."""
	doc = _load(name)
	_require_management(doc)
	if doc.priority != Priority.IDEA:
		frappe.throw(_("Only ideas and feedback have a review."))
	if review_status not in REVIEW_STATUSES:
		frappe.throw(_("Choose a review outcome."))
	notes = _note(notes)
	close = cint(close)
	if close and doc.status not in (Status.RECEIVED, Status.IN_PROGRESS):
		frappe.throw(_("This idea can't be closed while it is {0}.").format(_(doc.status)))

	now = now_datetime()
	doc.review_status = review_status
	doc.review_notes = notes
	doc.reviewed_by = frappe.session.user
	doc.reviewed_at = now
	_acknowledge(doc, now)
	remarks = _(review_status) + (f": {notes}" if notes else "")
	if close:
		doc.resolved_at = now
		doc.resolution_time = seconds_between(doc.creation, now)
		_move(doc, Status.RESOLVED, remarks)
		subject = _("Your idea {0} was reviewed and closed: {1}").format(doc.name, _(review_status))
	else:
		_save(doc)
		record_history(doc.name, "Review", remarks=remarks)
		subject = _("Your idea {0} was reviewed: {1}").format(doc.name, _(review_status))
	notify.notify(
		[doc.raised_by],
		subject,
		ISSUE,
		doc.name,
		"Idea Reviewed",
		f"review:{doc.name}:{review_status}:{close}:{now.isoformat()}",
	)
	return {"status": doc.status, "review_status": doc.review_status}


# ---------------------------------------------------------------------------- reporter actions
SOLVED = ("Yes", "No", "Partially")
FEEDBACK_MAX_PHOTOS = 3


def _satisfaction(rating, problem_solved):
	rating = cint(rating)
	if rating and not 1 <= rating <= 5:
		frappe.throw(_("Rating must be between 1 and 5."))
	if problem_solved and problem_solved not in SOLVED:
		frappe.throw(_("Choose Yes, No or Partially."))
	return rating, problem_solved or None


def confirm(
	name: str,
	rating: int | None = None,
	feedback: str | None = None,
	problem_solved: str | None = None,
	attachments=None,
) -> dict:
	"""The reporter accepts the solution: Solution Submitted -> Resolved.

	The rating is optional and never decides the outcome; only this explicit choice does.
	"""
	doc = _load(name)
	_require_reporter(doc)
	_require_status(doc, (Status.SOLUTION_SUBMITTED,), _("There is no solution waiting for your confirmation."))
	feedback = _note(feedback)
	rating, problem_solved = _satisfaction(rating, problem_solved)

	_feedback(doc, "Solution OK", feedback, rating, problem_solved, attachments)
	now = now_datetime()
	doc.resolved_at = now
	doc.resolution_time = seconds_between(doc.creation, now)
	_move(doc, Status.RESOLVED, feedback)
	notify.notify(
		[doc.assigned_to, doc.solution_by],
		_("{0} confirmed the solution. {1} is closed.").format(
			doc.employee_name or full_name(doc.raised_by), doc.name
		),
		ISSUE,
		doc.name,
		"Issue Resolved",
		f"confirm:{doc.name}:{cint(doc.reopen_count)}",
	)
	return {"status": doc.status}


def reopen(
	name: str,
	reason: str,
	rating: int | None = None,
	problem_solved: str | None = None,
	attachments=None,
) -> dict:
	"""The reporter says it is not fixed: Solution Submitted / Resolved -> Reopened.

	The previous solution, comments and feedback are kept; the issue starts a new cycle.
	"""
	doc = _load(name)
	_require_reporter(doc)
	_require_status(
		doc, (Status.SOLUTION_SUBMITTED, Status.RESOLVED), _("This issue is still being worked on.")
	)
	reason = _note(reason, required=True, label="what is still wrong")
	rating, problem_solved = _satisfaction(rating, problem_solved)

	if doc.status == Status.SOLUTION_SUBMITTED:
		_feedback(doc, "Solution Not OK", reason, rating, problem_solved, attachments)
	doc.reopen_count = cint(doc.reopen_count) + 1
	doc.resolved_at = None
	doc.resolution_time = None
	_move(doc, Status.REOPENED, reason)
	notify.notify(
		[doc.assigned_to, doc.solution_by],
		_("{0} was reopened by {1}").format(doc.name, doc.employee_name or full_name(doc.raised_by)),
		ISSUE,
		doc.name,
		"Issue Reopened",
		f"reopen:{doc.name}:{doc.reopen_count}",
	)
	return {"status": doc.status}


def rate(name: str, rating: int, problem_solved: str | None = None, feedback: str | None = None) -> dict:
	"""The reporter rates a closed issue (optional; one response per resolution cycle)."""
	doc = _load(name)
	_require_reporter(doc)
	_require_status(doc, (Status.RESOLVED,), _("You can rate an issue once it is closed."))
	rating, problem_solved = _satisfaction(rating, problem_solved)
	if not rating:
		frappe.throw(_("Choose a rating."))
	_feedback(doc, "Solution OK", _note(feedback), rating, problem_solved)
	return {"rated": True}


def _feedback(doc, verdict, feedback, rating, problem_solved=None, attachments=None):
	"""One final response per resolution cycle (unique index on issue + cycle)."""
	cycle = cint(doc.reopen_count) + 1
	if frappe.db.exists("Helpdesk Feedback", {"issue": doc.name, "cycle": cycle}):
		frappe.throw(_("You have already responded to this solution."))
	rows = files.claim_staged(attachments, max_photos=FEEDBACK_MAX_PHOTOS, max_voice=1)
	row = frappe.get_doc(
		{
			"doctype": "Helpdesk Feedback",
			"issue": doc.name,
			"solution": doc.current_solution,
			"verdict": verdict,
			"feedback": feedback,
			"score": rating or None,
			"rating": rating / 5 if rating else 0,  # Frappe Rating fields store 0..1
			"problem_solved": problem_solved,
			"cycle": cycle,
			"manager": doc.solution_by or doc.assigned_to,
			"department": doc.department,
			"attachments": rows,
			"submitted_by": frappe.session.user,
			"submitted_on": now_datetime(),
		}
	)
	row.flags.via_service = True
	row.insert(ignore_permissions=True)
	files.attach_files(rows, "Helpdesk Feedback", row.name)
