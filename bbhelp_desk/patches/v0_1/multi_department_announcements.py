"""Staff Announcement: 'Specific Department' (one Link) -> 'Specific Departments' (child table)."""

import frappe


def execute():
	rows = frappe.get_all(
		"Staff Announcement",
		filters={"target_audience": ["in", ["Specific Department", "Specific Departments"]]},
		fields=["name", "department"],
	)
	for r in rows:
		if r.department and not frappe.db.exists(
			"Announcement Department", {"parent": r.name, "parenttype": "Staff Announcement", "department": r.department}
		):
			doc = frappe.get_doc(
				{
					"doctype": "Announcement Department",
					"parent": r.name,
					"parenttype": "Staff Announcement",
					"parentfield": "selected_departments",
					"idx": 1,
					"department": r.department,
				}
			)
			doc.db_insert()
	frappe.db.sql(
		"update `tabStaff Announcement` set target_audience = 'Specific Departments' where target_audience = 'Specific Department'"
	)
