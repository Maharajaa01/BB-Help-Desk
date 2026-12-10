"""Task management endpoints for the /bbhelp app. Rules live in bbhelp_desk.services.tasks."""

import frappe

from bbhelp_desk.services import tasks


@frappe.whitelist(methods=["GET"])
def board() -> dict:
	return tasks.board()


@frappe.whitelist(methods=["GET"])
def list_tasks(
	scope: str = "mine",
	status: str = "active",
	designation: str | None = None,
	assigned_to: str | None = None,
	project: str | None = None,
) -> dict:
	return tasks.list_tasks(scope, status, designation, assigned_to, project)


@frappe.whitelist(methods=["GET"])
def designation_people(designation: str | None = None) -> dict:
	return tasks.designation_people(designation)


@frappe.whitelist(methods=["GET"])
def people() -> list[dict]:
	return tasks.people()


@frappe.whitelist(methods=["POST"])
def add_task(
	title: str,
	assigned_to: str | None = None,
	due_date: str | None = None,
	given_by: str | None = None,
	project: str | None = None,
) -> dict:
	return tasks.add_task(title, assigned_to, due_date, given_by, project)


@frappe.whitelist(methods=["POST"])
def set_status(name: str, status: str) -> dict:
	return tasks.set_status(name, status)


@frappe.whitelist(methods=["POST"])
def remove(name: str) -> dict:
	return tasks.remove(name)


@frappe.whitelist(methods=["POST"])
def add_tasks(
	titles: list | str,
	assigned_to: str | None = None,
	due_date: str | None = None,
	given_by: str | None = None,
	project: str | None = None,
) -> dict:
	return tasks.add_tasks(titles, assigned_to, due_date, given_by, project)


@frappe.whitelist(methods=["GET"])
def photo(user: str):
	return tasks.photo(user)
