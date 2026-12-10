"""Duty Round Plan: a bike round and/or walking round planned ahead for one timing of one day.

Rounds are not needed every day, so management plans them only when wanted, for today or a
later date, before the timing's duty list (Duty Roster) is made. Named ``DRND-<date>-<HHMM>``
(one plan per timing per day). When the list is made the plan's people are added to it; once
the list exists its rows are what count. Managed through bbhelp_desk.services.duty.
"""

import frappe
from frappe.model.document import Document
from frappe.utils import get_time, getdate

PEOPLE = ("bike_rider", "pillion", "walker_1", "walker_2")


def round_plan_name(duty_date, leave_time) -> str:
	return f"DRND-{getdate(duty_date).isoformat()}-{get_time(leave_time).strftime('%H%M')}"


class DutyRoundPlan(Document):
	def autoname(self):
		self.name = round_plan_name(self.duty_date, self.leave_time)

	def validate(self):
		for field in PEOPLE:
			value = self.get(field)
			self.set(f"{field}_name", frappe.db.get_value("Employee", value, "employee_name") if value else None)
