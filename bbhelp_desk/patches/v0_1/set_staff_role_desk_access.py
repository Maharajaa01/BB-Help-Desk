import frappe

from bbhelp_desk.constants import ROLE_STAFF


def execute():
	"""DocType sync creates referenced roles with desk access on; staff only use the /bbhelp app."""
	if frappe.db.exists("Role", ROLE_STAFF):
		role = frappe.get_doc("Role", ROLE_STAFF)
		if role.desk_access:
			role.desk_access = 0
			role.save(ignore_permissions=True)
