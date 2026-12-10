"""To-do endpoints for the /bbhelp app. Rules live in bbhelp_desk.services.todos."""

import frappe

from bbhelp_desk.services import todos


@frappe.whitelist(methods=["GET"])
def list_todos(scope: str = "mine", status: str = "Open") -> dict:
	return todos.list_todos(scope, status)


@frappe.whitelist(methods=["GET"])
def people() -> list[dict]:
	return todos.people()


@frappe.whitelist(methods=["POST"])
def add_todo(
	text: str, date: str | None = None, priority: str = "Medium", allocated_to: str | None = None, issue: str | None = None
) -> dict:
	return todos.add_todo(text, date, priority, allocated_to, issue)


@frappe.whitelist(methods=["POST"])
def set_done(name: str, done: int = 1) -> dict:
	return todos.set_done(name, done)


@frappe.whitelist(methods=["POST"])
def remove(name: str) -> dict:
	return todos.remove(name)


@frappe.whitelist(methods=["POST"])
def add_todos(
	texts: list | str, date: str | None = None, priority: str = "Medium", allocated_to: str | None = None
) -> dict:
	return todos.add_todos(texts, date, priority, allocated_to)
