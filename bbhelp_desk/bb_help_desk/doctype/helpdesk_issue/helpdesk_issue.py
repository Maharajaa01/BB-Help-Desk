"""Helpdesk Issue controller.

The controller guarantees invariants no matter how a save happens (desk form, REST, service):

* reporter fields always come from the logged-in user, never from the request;
* response targets are set once at creation from Helpdesk Settings;
* workflow/SLA fields can only change when the service layer sets ``flags.via_service``;
* status changes follow ``constants.TRANSITIONS``;
* "MD Only" issues can only be assigned to MD users, and only an MD may change visibility;
* app issues (``app_name`` set, "Report App Issue") always go to the Software Developer and MD.

Who may perform an action (accept, assign, submit a solution, confirm...) is decided by the
service layer in ``bbhelp_desk.services``.
"""

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import cstr, flt, get_datetime, now_datetime

from bbhelp_desk import permissions
from bbhelp_desk.constants import (
	APP_NAMES,
	DIRECT_RESOLVE_FROM,
	ROLE_MD,
	TRANSITIONS,
	Priority,
	RequestType,
	ReviewStatus,
	Status,
	Visibility,
)
from bbhelp_desk.utils import add_hours, add_minutes, employee_for_user, full_name, next_review_date, setting_int

# Fields owned by the workflow. Clients can never set them directly.
PROTECTED_FIELDS = (
	"status",
	"raised_by",
	"employee",
	"employee_name",
	"designation",
	"assigned_to",
	"assigned_to_name",
	"assigned_by",
	"assigned_at",
	"accepted_by",
	"accepted_at",
	"ack_due_by",
	"due_by",
	"acknowledged_at",
	"first_response_time",
	"resolved_at",
	"resolution_time",
	"is_overdue",
	"overdue_since",
	"escalation_level",
	"escalated_at",
	"escalation_reason",
	"current_solution",
	"solution_by",
	"solution_submitted_at",
	"reopen_count",
	"review_status",
	"review_week",
	"reviewed_by",
	"reviewed_at",
	"review_notes",
)

# Reporter content that only the service layer (e.g. MD corrections) may edit after creation.
CONTENT_FIELDS = (
	"subject",
	"description",
	"issue_type",
	"priority",
	"department",
	"helpdesk_class",
	"app_name",
	"request_type",
)


class HelpdeskIssue(Document):
	def before_insert(self):
		self._reset_protected_fields()
		self._set_reporter()
		self.status = Status.RECEIVED
		self._apply_app_issue()
		self._set_targets()

	def validate(self):
		self.subject = (self.subject or "").strip()
		self.description = (self.description or "").strip()
		if not self.subject:
			frappe.throw(_("Please enter a subject."))
		if not self.description:
			frappe.throw(_("Please describe the issue."))

		if self.is_new():
			self._guard_developer_visibility()
		else:
			self._guard_protected_fields()
			self._guard_visibility_change()
			self._validate_status_transition()
		self._validate_confidential_assignment()
		self._validate_attachments()

	# ------------------------------------------------------------------ creation
	def _reset_protected_fields(self):
		"""Drop anything a client tried to pre-fill on workflow fields."""
		if self.flags.via_service:
			return
		meta = self.meta
		for fieldname in PROTECTED_FIELDS:
			df = meta.get_field(fieldname)
			self.set(fieldname, self.cast(df.default, df) if df and df.default is not None else None)

	def _set_reporter(self):
		# Only the service layer may file on someone else's behalf (e.g. tests, imports).
		if not (self.flags.via_service and self.raised_by):
			self.raised_by = frappe.session.user

		emp = employee_for_user(self.raised_by)
		if emp:
			self.employee = emp.name
			self.employee_name = emp.employee_name
			self.designation = emp.designation
			self.department = emp.department  # always the reporter's own department
		else:
			self.employee = None
			self.employee_name = full_name(self.raised_by)

	def _apply_app_issue(self):
		"""An app issue / feature request is handled by the Software Developer(s) and the MD.

		A feature request follows the idea path (weekly review, no SLA, can be closed directly);
		an app issue keeps the reporter's urgency like any problem report.
		"""
		if not (self.app_name or self.request_type):
			return
		if self.app_name not in APP_NAMES:
			frappe.throw(_("Choose which app this is about."))
		if self.request_type not in RequestType.ALL:
			frappe.throw(_("Choose whether this is an issue or a feature request."))
		self.visibility = Visibility.DEVELOPER
		if self.request_type == RequestType.FEATURE:
			self.issue_type = "Suggestion"
			self.priority = Priority.IDEA
		else:
			self.issue_type = "Complaint"
			if self.priority not in (Priority.URGENT, Priority.NORMAL):
				self.priority = Priority.NORMAL

	def _set_targets(self):
		created = now_datetime()
		self.ack_due_by = None
		self.due_by = None
		self.review_status = None
		self.review_week = None

		if self.priority == Priority.URGENT:
			self.ack_due_by = add_minutes(created, setting_int("urgent_ack_minutes", 15))
			self.due_by = add_hours(created, setting_int("urgent_resolution_hours", 4))
		elif self.priority == Priority.NORMAL:
			self.due_by = add_hours(created, setting_int("normal_resolution_hours", 24))
		else:
			self.review_status = ReviewStatus.PENDING
			self.review_week = next_review_date(created)

	# ------------------------------------------------------------------ guards
	def _guard_protected_fields(self):
		if self.flags.via_service:
			return
		changed = [f for f in PROTECTED_FIELDS + CONTENT_FIELDS if self._changed(f)]
		if changed:
			labels = ", ".join(_(self.meta.get_label(f)) for f in changed)
			frappe.throw(
				_("These fields can only be changed through Helpdesk actions: {0}").format(labels),
				frappe.PermissionError,
			)

	def _changed(self, fieldname) -> bool:
		"""Like has_value_changed, but tolerant of form saves sending datetimes/numbers as strings."""
		before = self.get_doc_before_save()
		if not before:
			return False
		old, new = before.get(fieldname), self.get(fieldname)
		if not old and not new:
			return False
		fieldtype = self.meta.get_field(fieldname).fieldtype
		if fieldtype in ("Datetime", "Date"):
			return (get_datetime(old) if old else None) != (get_datetime(new) if new else None)
		if fieldtype in ("Int", "Float", "Duration", "Check"):
			return flt(old) != flt(new)
		return cstr(old) != cstr(new)

	def _guard_visibility_change(self):
		if not self._changed("visibility"):
			return
		if not permissions.is_md():
			frappe.throw(_("Only the MD can change who can see an issue."), frappe.PermissionError)

	def _guard_developer_visibility(self):
		if self.app_name:
			return  # anyone may send an app issue to the developers
		if self.visibility == Visibility.DEVELOPER and not permissions.is_md():
			frappe.throw(_("Only the MD can share an issue with the Software Developer."), frappe.PermissionError)

	def _validate_status_transition(self):
		if not self._changed("status"):
			return
		before = self.get_doc_before_save()
		old, new = before.status, self.status
		if new not in TRANSITIONS.get(old, set()):
			frappe.throw(_("An issue cannot move from {0} to {1}.").format(_(old), _(new)))
		if (
			new == Status.RESOLVED
			and old in DIRECT_RESOLVE_FROM
			and self.priority != Priority.IDEA
			and not self.flags.direct_close
		):
			frappe.throw(_("Submit a solution first. The reporter confirms it before the issue is resolved."))

	def _validate_confidential_assignment(self):
		if self.visibility == Visibility.DEVELOPER:
			for fieldname in ("assigned_to", "accepted_by"):
				user = self.get(fieldname)
				if user and not permissions.can_read_issue(self, user, management_only=True):
					frappe.throw(
						_("Only the MD or a Software Developer can handle this issue. {0} cannot.").format(full_name(user)),
						frappe.PermissionError,
					)
			return
		if self.visibility != Visibility.MD_ONLY:
			return
		for fieldname in ("assigned_to", "accepted_by"):
			user = self.get(fieldname)
			if user and user != "Administrator" and ROLE_MD not in frappe.get_roles(user):
				frappe.throw(
					_("MD Only issues can only be handled by the MD. {0} is not an MD.").format(full_name(user)),
					frappe.PermissionError,
				)

	def _validate_attachments(self):
		for row in self.attachments:
			if row.file_url and not row.file_url.startswith("/private/files/"):
				frappe.throw(_("Row {0}: attachments must be private files.").format(row.idx))
			if not row.uploaded_by:
				row.uploaded_by = frappe.session.user
			if not row.uploaded_on:
				row.uploaded_on = now_datetime()

	def on_trash(self):
		# Remove the issue's log records so nothing orphaned (and possibly confidential) remains.
		for doctype in ("Helpdesk Comment", "Helpdesk Status History", "Helpdesk Assignment", "Helpdesk Feedback"):
			frappe.db.delete(doctype, {"issue": self.name})
