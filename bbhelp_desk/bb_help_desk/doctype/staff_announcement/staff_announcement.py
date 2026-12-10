"""Staff Announcement. All changes go through bbhelp_desk.services.announcements."""

import frappe
from frappe import _
from frappe.model.document import Document


class StaffAnnouncement(Document):
	def validate(self):
		if not self.flags.via_service and "System Manager" not in frappe.get_roles():
			frappe.throw(_("Announcements can only be changed from the BB Helpdesk app."), frappe.PermissionError)
		if self.publish_date and self.expiry_date and self.expiry_date <= self.publish_date:
			frappe.throw(_("The expiry date must be after the publish date."))
		for row in self.attachments:
			if row.file_url and not row.file_url.startswith("/private/files/"):
				frappe.throw(_("Row {0}: attachments must be private files.").format(row.idx))

	def on_trash(self):
		frappe.db.delete("Announcement Acknowledgement", {"announcement": self.name})
