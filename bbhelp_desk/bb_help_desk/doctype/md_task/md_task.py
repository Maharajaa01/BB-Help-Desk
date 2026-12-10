"""MD Task controller.

* The MD can assign tasks to any management user, or keep a personal task (assigned to self).
* A Senior Manager can assign tasks to managers, other senior managers or themselves.
* The assignee may only update status, remarks and attachments; everything else stays with
  whoever assigned the task (or the MD).
"""

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import getdate, now_datetime, today

from bbhelp_desk import permissions
from bbhelp_desk.constants import MANAGEMENT_ROLES, ROLE_MANAGER, ROLE_SENIOR_MANAGER
from bbhelp_desk.utils import full_name

ASSIGNEE_EDITABLE = {"status", "remarks", "attachments", "completed_at", "is_overdue", "modified", "modified_by"}
CLOSED = ("Completed", "Cancelled")


class MDTask(Document):
	def before_insert(self):
		if not (self.flags.via_service and self.assigned_by):
			self.assigned_by = frappe.session.user

	def validate(self):
		self.task_title = (self.task_title or "").strip()
		self.assigned_to_name = full_name(self.assigned_to)
		self.is_personal = int(self.assigned_to == self.assigned_by)

		if self.is_new():
			self._validate_assignee()
		else:
			self._guard_assignee_edits()

		if self.status == "Completed":
			self.completed_at = self.completed_at or now_datetime()
		else:
			self.completed_at = None
		self.is_overdue = int(
			bool(self.due_date) and self.status not in CLOSED and getdate(self.due_date) < getdate(today())
		)

	def _validate_assignee(self):
		if self.assigned_to == self.assigned_by:
			return
		assignee_roles = set(frappe.get_roles(self.assigned_to))
		if not assignee_roles.intersection(MANAGEMENT_ROLES):
			frappe.throw(_("Tasks can only be assigned to managers, senior managers or the MD."))
		if permissions.is_md(self.assigned_by):
			return
		if ROLE_SENIOR_MANAGER in frappe.get_roles(self.assigned_by):
			if assignee_roles.intersection({ROLE_MANAGER, ROLE_SENIOR_MANAGER}):
				return
			frappe.throw(_("Senior managers can assign tasks to managers and senior managers only."))
		frappe.throw(_("You are not allowed to assign tasks to others."), frappe.PermissionError)

	def _guard_assignee_edits(self):
		user = frappe.session.user
		if self.flags.via_service or permissions.is_md(user) or user == self.assigned_by:
			return
		before = self.get_doc_before_save()
		for df in self.meta.fields:
			if df.fieldname in ASSIGNEE_EDITABLE or df.fieldtype in ("Section Break", "Column Break", "Tab Break"):
				continue
			old, new = before.get(df.fieldname), self.get(df.fieldname)
			if (old or None) != (new or None) and str(old or "") != str(new or ""):
				frappe.throw(
					_("Only the person who assigned this task can change {0}.").format(_(df.label)),
					frappe.PermissionError,
				)
