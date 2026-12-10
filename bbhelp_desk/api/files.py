"""Serve attachments of suggestions and announcements after the Python access rules allow it.

Staff have no DocType access to these records (so desk/REST can't leak anonymous authors or
drafts); their files are therefore streamed from here instead of /private/files.
"""

import mimetypes

import frappe
from frappe import _

from bbhelp_desk.services import announcements, suggestions


@frappe.whitelist(methods=["GET"])
def get(doctype: str, name: str, url: str):
	if doctype == "Staff Suggestion":
		suggestions.get_access(name)
	elif doctype == "Suggestion Comment":
		suggestion = frappe.db.get_value("Suggestion Comment", name, "suggestion")
		if not suggestion:
			raise frappe.DoesNotExistError
		suggestions.get_access(suggestion)
	elif doctype == "Staff Announcement":
		announcements.get_access(name)
	else:
		raise frappe.PermissionError

	if not frappe.db.exists("Helpdesk Attachment", {"parenttype": doctype, "parent": name, "file_url": url}):
		raise frappe.DoesNotExistError
	file = frappe.get_all(
		"File",
		filters={"file_url": url, "attached_to_doctype": doctype, "attached_to_name": name, "is_private": 1},
		fields=["name", "file_name"],
		limit=1,
	)
	if not file:
		raise frappe.DoesNotExistError
	doc = frappe.get_doc("File", file[0].name)
	content_type = mimetypes.guess_type(doc.file_name)[0] or "application/octet-stream"
	frappe.local.response.update(
		{
			"type": "download",
			"filename": doc.file_name,
			"filecontent": doc.get_content(),
			"content_type": content_type,
			"display_content_as": "inline",
		}
	)
