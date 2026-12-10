"""Announcement endpoints. All rules live in bbhelp_desk.services.announcements."""

import frappe

from bbhelp_desk.services import announcements as svc


@frappe.whitelist(methods=["GET"])
def feed(section: str = "recent", search: str | None = None, start: int = 0, page_length: int = 20) -> dict:
	return svc.feed(section, search, start, page_length)


@frappe.whitelist(methods=["GET"])
def get(name: str) -> dict:
	return svc.get(name)


@frappe.whitelist(methods=["POST"])
def acknowledge(name: str) -> dict:
	return svc.acknowledge(name)


@frappe.whitelist(methods=["POST"])
def save(
	values: dict | str,
	name: str | None = None,
	attachments: list | str | None = None,
	keep_attachments: list | str | None = None,
) -> dict:
	return svc.save(values, name, attachments, keep_attachments)


@frappe.whitelist(methods=["POST"])
def publish(name: str) -> dict:
	return svc.publish(name)


@frappe.whitelist(methods=["POST"])
def archive(name: str, archived: int = 1) -> dict:
	return svc.archive(name, archived)


@frappe.whitelist(methods=["POST"])
def delete_draft(name: str) -> dict:
	return svc.delete_draft(name)


@frappe.whitelist(methods=["GET"])
def manage_list(status: str | None = None, search: str | None = None, start: int = 0, page_length: int = 20) -> dict:
	return svc.manage_list(status, search, start, page_length)


@frappe.whitelist(methods=["GET"])
def report(
	announcement: str | None = None,
	department: str | None = None,
	employee: str | None = None,
	ack_status: str | None = None,
	start: int = 0,
	page_length: int = 50,
) -> dict:
	return svc.report(announcement, department, employee, ack_status, start, page_length)


@frappe.whitelist(methods=["GET"])
def employees(search: str | None = None) -> list[dict]:
	"""Employee picker for 'Selected Employees' (management only; Active employees with a login only)."""
	svc._require_management()
	filters = {"status": "Active", "user_id": ["is", "set"]}
	or_filters = None
	if (search or "").strip():
		like = f"%{search.strip()}%"
		or_filters = [["employee_name", "like", like], ["name", "like", like]]
	return frappe.get_all(
		"Employee",
		filters=filters,
		or_filters=or_filters,
		fields=["name", "employee_name", "department", "designation"],
		order_by="employee_name asc",
		limit_page_length=1000,
		ignore_permissions=True,
	)
