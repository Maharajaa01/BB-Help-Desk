"""Duty Roster: who stands where for one student leaving time on one day.

Named ``DUTY-<date>-<HHMM>`` so a slot can only ever be allocated once per day (a second,
concurrent allocation fails on the primary key instead of making a duplicate list).
The /bbhelp app reaches rosters only through bbhelp_desk.services.duty.
"""

from frappe.model.document import Document
from frappe.utils import get_time, getdate

from bbhelp_desk.utils import full_name


def roster_name(duty_date, leave_time) -> str:
	return f"DUTY-{getdate(duty_date).isoformat()}-{get_time(leave_time).strftime('%H%M')}"


class DutyRoster(Document):
	def autoname(self):
		self.name = roster_name(self.duty_date, self.leave_time)

	def validate(self):
		import frappe

		for row in self.assignments:
			if row.employee:
				emp = frappe.db.get_value("Employee", row.employee, ["employee_name", "user_id"], as_dict=True)
				row.employee_name = (emp.employee_name if emp else None) or full_name(emp.user_id if emp else None)
				row.user = emp.user_id if emp else None
			else:
				row.employee_name = row.user = None
				row.reached = 0
			row.substitute_for_name = (
				frappe.db.get_value("Employee", row.substitute_for, "employee_name") if row.substitute_for else None
			)
			if not row.reached:
				row.reached_at = row.reached_by = row.latitude = row.longitude = row.accuracy_m = None
