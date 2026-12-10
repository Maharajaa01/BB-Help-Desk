"""Helpdesk Project: issues, ideas and tasks can optionally be mapped to one.

Created and edited from the /bbhelp app through bbhelp_desk.services.projects (Manager,
Senior Manager and MD); helpdesk roles only have read access in desk.
"""

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import getdate

from bbhelp_desk.utils import full_name


class HelpdeskProject(Document):
	def validate(self):
		self.project_name = " ".join((self.project_name or "").split())
		if not self.project_name:
			frappe.throw(_("Give the project a name."))
		self.description = (self.description or "").strip() or None
		if self.start_date and self.end_date and getdate(self.end_date) < getdate(self.start_date):
			frappe.throw(_("The end date can't be before the start date."))
		if self.is_new():
			self.created_by = self.created_by or frappe.session.user
			self.created_by_name = full_name(self.created_by)

	def on_trash(self):
		for doctype in LINKED_DOCTYPES:
			if frappe.db.exists(doctype, {"project": self.name}):
				frappe.throw(_("Remove the issues, ideas and tasks from this project before deleting it."))


LINKED_DOCTYPES = ("Helpdesk Issue", "Staff Suggestion", "Staff Task")
