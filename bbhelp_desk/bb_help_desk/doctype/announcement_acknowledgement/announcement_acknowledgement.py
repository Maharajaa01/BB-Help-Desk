import frappe
from frappe.model.document import Document
from frappe.model.naming import make_autoname


class AnnouncementAcknowledgement(Document):
	def autoname(self):
		# ANN-26-00001-0001: the announcement's name plus a counter local to that announcement
		self.name = make_autoname(f"{self.announcement}-.####", doc=self)


def on_doctype_update():
	frappe.db.add_unique(
		"Announcement Acknowledgement", ["announcement", "user"], constraint_name="unique_announcement_user"
	)
