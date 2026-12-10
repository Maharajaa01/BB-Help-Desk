"""Duty Substitute: who stands in for an absent standing-team member on one day only.

Named ``DSUB-<date>-<employee>`` so a member has at most one replacement per day. The next day
the configured member is allocated again. Managed through bbhelp_desk.services.duty.
"""

import frappe
from frappe.model.document import Document
from frappe.utils import getdate


def substitute_name(duty_date, employee) -> str:
	return f"DSUB-{getdate(duty_date).isoformat()}-{employee}"


class DutySubstitute(Document):
	def autoname(self):
		self.name = substitute_name(self.duty_date, self.employee)

	def validate(self):
		self.employee_name = frappe.db.get_value("Employee", self.employee, "employee_name")
		emp = frappe.db.get_value("Employee", self.substitute, ["employee_name", "user_id"], as_dict=True) or {}
		self.substitute_name = emp.get("employee_name")
		self.substitute_user = emp.get("user_id")
