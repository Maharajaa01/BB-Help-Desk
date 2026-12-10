"""Shift Handover controller.

Pending issues listed on a handover become visible (subject + status) to the receiving
employee, so only issues the author can already see are allowed, and "MD Only" issues are
never allowed.
"""

import frappe
from frappe import _
from frappe.model.document import Document

from bbhelp_desk import permissions
from bbhelp_desk.constants import Visibility


class ShiftHandover(Document):
	def before_insert(self):
		self.created_by = frappe.session.user

	def validate(self):
		self._set_people()
		self._validate_pending_issues()

	def _set_people(self):
		if self.from_employee == self.to_employee:
			frappe.throw(_("Handover must be to a different employee."))

		for side in ("from", "to"):
			emp = frappe.db.get_value(
				"Employee", self.get(f"{side}_employee"), ["employee_name", "user_id"], as_dict=True
			)
			if not emp:
				frappe.throw(_("Employee {0} not found.").format(self.get(f"{side}_employee")))
			self.set(f"{side}_employee_name", emp.employee_name)
			self.set(f"{side}_user", emp.user_id)

		user = frappe.session.user
		ctx = permissions.get_context(user)
		if self.is_new() and not (ctx.is_admin or ctx.is_md or ctx.is_senior) and self.from_user != user:
			frappe.throw(_("You can only hand over your own shift."), frappe.PermissionError)

	def _validate_pending_issues(self):
		seen = set()
		author = self.created_by or self.owner or frappe.session.user
		for row in self.pending_issues:
			if row.issue in seen:
				frappe.throw(_("Row {0}: issue {1} is listed twice.").format(row.idx, row.issue))
			seen.add(row.issue)
			issue = frappe.db.get_value(
				"Helpdesk Issue",
				row.issue,
				["subject", "status", *permissions.ISSUE_FIELDS],
				as_dict=True,
			)
			if not issue:
				frappe.throw(_("Row {0}: issue {1} does not exist.").format(row.idx, row.issue))
			if issue.visibility != Visibility.MANAGEMENT:
				frappe.throw(_("Row {0}: confidential issues cannot be added to a handover.").format(row.idx))
			if not permissions.can_read_issue(issue, author):
				frappe.throw(_("Row {0}: you do not have access to issue {1}.").format(row.idx, row.issue))
			row.subject = issue.subject
			row.status = issue.status
