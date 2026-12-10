import frappe
from frappe import _
from frappe.model.document import Document

from bbhelp_desk import permissions
from bbhelp_desk.constants import ROLE_MANAGER


class HelpdeskSettings(Document):
	def validate(self):
		for fieldname in ("urgent_ack_minutes", "urgent_resolution_hours", "normal_resolution_hours"):
			if (self.get(fieldname) or 0) <= 0:
				frappe.throw(_("{0} must be greater than zero.").format(_(self.meta.get_label(fieldname))))

		seen = set()
		for row in self.manager_scopes:
			key = (row.manager, row.department)
			if key in seen:
				frappe.throw(_("Row {0}: duplicate manager and department.").format(row.idx))
			seen.add(key)
			if ROLE_MANAGER not in frappe.get_roles(row.manager):
				frappe.throw(
					_("Row {0}: {1} does not have the {2} role.").format(row.idx, row.manager, ROLE_MANAGER)
				)

	def on_update(self):
		permissions.clear_context_cache()
