import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import now_datetime

from bbhelp_desk import permissions
from bbhelp_desk.utils import full_name

# Comment types only management may post (the reporter may post plain comments).
MANAGEMENT_TYPES = ("Progress Update", "Management Remark", "Solution")


class HelpdeskComment(Document):
	def before_insert(self):
		if not (self.flags.via_service and self.commented_by):
			self.commented_by = frappe.session.user
		self.commented_by_name = full_name(self.commented_by)

	def validate(self):
		if not self.is_new() and not self.flags.via_service:
			frappe.throw(_("Comments cannot be edited."), frappe.PermissionError)

		self.content = (self.content or "").strip()
		if not self.content and not self.attachments:
			frappe.throw(_("Add a note, a photo or a voice recording."))

		if self.comment_type == "Management Remark":
			self.is_internal = 1

		issue = permissions._load_issue(self.issue)
		if not issue:
			frappe.throw(_("Issue {0} does not exist.").format(self.issue))

		needs_management = self.is_internal or self.comment_type in MANAGEMENT_TYPES
		if not permissions.can_read_issue(issue, self.commented_by, management_only=needs_management):
			frappe.throw(_("You cannot comment on this issue."), frappe.PermissionError)

		for row in self.attachments:
			if row.file_url and not row.file_url.startswith("/private/files/"):
				frappe.throw(_("Row {0}: attachments must be private files.").format(row.idx))
			row.uploaded_by = row.uploaded_by or self.commented_by
			row.uploaded_on = row.uploaded_on or now_datetime()
