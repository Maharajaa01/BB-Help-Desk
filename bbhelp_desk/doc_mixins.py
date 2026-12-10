"""Base classes shared by several DocType controllers."""

import frappe
from frappe import _
from frappe.model.document import Document


class ImmutableLog(Document):
	"""Audit records (status history, assignments, feedback) are written once by the service
	layer and never edited afterwards."""

	def validate(self):
		if not self.is_new() and not self.flags.via_service:
			frappe.throw(_("{0} records cannot be edited.").format(_(self.doctype)), frappe.PermissionError)
