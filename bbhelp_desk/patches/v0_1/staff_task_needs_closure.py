"""Mark open Staff Tasks given by a manager or senior manager as "giver closes": from now on the
worker's "Done" waits for the giver to close the task. Completed tasks are left as they are."""

import frappe


def execute():
	if not frappe.db.has_column("Staff Task", "needs_closure"):
		return
	from bbhelp_desk.services.tasks import ACTIVE, giver_closes

	rows = frappe.get_all(
		"Staff Task",
		filters={"status": ["in", ACTIVE], "needs_closure": 0},
		fields=["name", "assigned_to", "assigned_by"],
	)
	for r in rows:
		if giver_closes(r.assigned_by, r.assigned_to):
			frappe.db.set_value("Staff Task", r.name, "needs_closure", 1, update_modified=False)
