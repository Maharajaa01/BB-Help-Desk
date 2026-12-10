"""Fill Staff Task.given_by for tasks created before it was asked: "Self" for your own task,
else the level of the person who gave it (MD > Senior Manager > Manager)."""

import frappe


def execute():
	if not frappe.db.has_column("Staff Task", "given_by"):
		return
	from bbhelp_desk.services.tasks import GIVEN_BY_SELF, role_given_by

	rows = frappe.get_all(
		"Staff Task",
		filters={"given_by": ["in", ["", None]]},
		fields=["name", "assigned_to", "assigned_by"],
	)
	levels = {}
	for r in rows:
		if not r.assigned_by or r.assigned_by == r.assigned_to:
			value = GIVEN_BY_SELF
		else:
			if r.assigned_by not in levels:
				levels[r.assigned_by] = role_given_by(r.assigned_by)
			value = levels[r.assigned_by]
		frappe.db.set_value("Staff Task", r.name, "given_by", value, update_modified=False)
