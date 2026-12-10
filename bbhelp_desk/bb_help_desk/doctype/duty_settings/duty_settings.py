"""Duty Settings: street duty timings, standing posts and each timing's fixed standing team.

Only the team, the day's replacements and round staff (and the management team) see the Duty screen in the /bbhelp app.
Edited from the app through bbhelp_desk.services.duty (or here by a System Manager).
"""

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import get_time


class DutySettings(Document):
	def validate(self):
		slot_times = {get_time(s.leave_time).strftime("%H:%M") for s in self.slots}
		seen = set()
		for m in self.members:
			if not m.leave_time or get_time(m.leave_time).strftime("%H:%M") not in slot_times:
				frappe.throw(_("Row {0}: {1} needs the start time of one of the duty timings.").format(m.idx, m.employee))
			key = (m.employee, get_time(m.leave_time).strftime("%H:%M"))
			if key in seen:
				frappe.throw(_("Row {0}: {1} is mapped twice in the same timing.").format(m.idx, m.employee))
			seen.add(key)
			emp = frappe.db.get_value("Employee", m.employee, ["employee_name", "user_id"], as_dict=True) or {}
			m.employee_name = emp.get("employee_name")
			m.user = emp.get("user_id")

		times = set()
		for s in self.slots:
			t = get_time(s.leave_time).strftime("%H:%M")
			if t in times:
				frappe.throw(_("Two timings leave at {0}.").format(t))
			times.add(t)
			if not s.duty_minutes or s.duty_minutes < 5:
				s.duty_minutes = 30
		for n in ("generate_before_minutes", "reach_before_minutes"):
			if (self.get(n) or 0) < 0:
				self.set(n, 0)
