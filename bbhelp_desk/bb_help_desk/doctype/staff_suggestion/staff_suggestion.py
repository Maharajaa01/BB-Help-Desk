"""Staff Suggestion. All changes go through bbhelp_desk.services.suggestions."""

import frappe
from frappe import _
from frappe.model.document import Document


class StaffSuggestion(Document):
	def validate(self):
		if not self.flags.via_service and "System Manager" not in frappe.get_roles():
			frappe.throw(_("Suggestions can only be changed from the BB Helpdesk app."), frappe.PermissionError)
		self.title = (self.title or "").strip()
		self.description = (self.description or "").strip()
		for row in self.attachments:
			if row.file_url and not row.file_url.startswith("/private/files/"):
				frappe.throw(_("Row {0}: attachments must be private files.").format(row.idx))

	def on_trash(self):
		for doctype in ("Suggestion Vote", "Suggestion Comment", "Suggestion Status History"):
			frappe.db.delete(doctype, {"suggestion": self.name})
