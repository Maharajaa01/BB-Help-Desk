import frappe
from frappe.model.naming import make_autoname

ACK = "Announcement Acknowledgement"


def execute():
	"""Rename hash-named acknowledgement rows to <announcement>-#### (nothing links to them)."""
	rows = frappe.get_all(ACK, fields=["name", "announcement"], order_by="announcement asc, creation asc, name asc")
	for row in rows:
		if row.name.startswith(f"{row.announcement}-"):
			continue
		new_name = make_autoname(f"{row.announcement}-.####")
		frappe.db.sql(f"update `tab{ACK}` set name = %s where name = %s", (new_name, row.name))
