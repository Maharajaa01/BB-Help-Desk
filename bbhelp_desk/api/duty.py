"""Street duty endpoints for the /bbhelp app. Rules live in bbhelp_desk.services.duty."""

import frappe

from bbhelp_desk.services import duty


@frappe.whitelist(methods=["GET"])
def view(date: str | None = None, leave_time: str | None = None) -> dict:
	return duty.view(date, leave_time)


@frappe.whitelist(methods=["GET"])
def mine() -> dict:
	return duty.my_duties()


@frappe.whitelist(methods=["POST"])
def mark_reached(roster: str, row: str, latitude=None, longitude=None, accuracy=None) -> dict:
	return duty.mark_reached(roster, row, latitude, longitude, accuracy)


@frappe.whitelist(methods=["POST"])
def set_reached(roster: str, row: str, reached: int = 1) -> dict:
	return duty.set_reached(roster, row, reached)


@frappe.whitelist(methods=["POST"])
def swap(roster: str, row: str, other_row: str) -> dict:
	return duty.swap(roster, row, other_row)


@frappe.whitelist(methods=["POST"])
def replace_for_day(employee: str, substitute: str | None = None, date: str | None = None) -> dict:
	return duty.replace_for_day(date, employee, substitute)


@frappe.whitelist(methods=["POST"])
def set_rounds(roster: str, bike_rider: str | None = None, pillion: str | None = None, walkers=None) -> dict:
	return duty.set_rounds(roster, bike_rider, pillion, walkers)


@frappe.whitelist(methods=["POST"])
def plan_rounds(leave_times, date: str | None = None, bike_rider: str | None = None, pillion: str | None = None, walkers=None) -> dict:
	return duty.plan_rounds(date, leave_times, bike_rider, pillion, walkers)


@frappe.whitelist(methods=["GET"])
def people(date: str | None = None) -> list:
	return duty.people(date)


@frappe.whitelist(methods=["POST"])
def allocate_now(leave_time: str, staff_count: int | None = None, points=None) -> dict:
	return duty.allocate_now(leave_time, staff_count, points)


@frappe.whitelist(methods=["POST"])
def reallocate(roster: str, staff_count: int | None = None, points=None) -> dict:
	return duty.reallocate(roster, staff_count, points)


@frappe.whitelist(methods=["GET"])
def get_settings() -> dict:
	return duty.get_settings()


@frappe.whitelist(methods=["POST"])
def save_settings(data: dict | str) -> dict:
	return duty.save_settings(data)


@frappe.whitelist(methods=["GET"])
def report(from_date: str | None = None, to_date: str | None = None, employee: str | None = None) -> dict:
	return duty.report(from_date, to_date, employee)


@frappe.whitelist(methods=["POST"])
def set_slot_staff(leave_time: str, staff_count: int, points=None) -> dict:
	return duty.set_slot_staff(leave_time, staff_count, points)


@frappe.whitelist(methods=["POST"])
def staff_timing(leave_time: str, places, allocate: int = 1) -> dict:
	return duty.staff_timing(leave_time, places, bool(int(allocate)))
