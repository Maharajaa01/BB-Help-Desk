"""Fill Staff Task.designation (tasks are now grouped by designation) from the assignee's Employee."""

import frappe


def execute():
	if not frappe.db.exists("DocType", "Employee") or not frappe.db.has_column("Staff Task", "designation"):
		return
	frappe.db.sql(
		"""
		update `tabStaff Task` t
		join `tabEmployee` e on e.user_id = t.assigned_to and e.status = 'Active'
		set t.designation = e.designation
		where ifnull(t.designation, '') = ''
		"""
	)
