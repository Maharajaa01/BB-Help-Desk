"""Project endpoints for the /bbhelp app. Rules live in bbhelp_desk.services.projects."""

import frappe

from bbhelp_desk.services import projects


@frappe.whitelist(methods=["GET"])
def list_projects(status: str | None = None, search: str | None = None) -> dict:
	return projects.list_projects(status, search)


@frappe.whitelist(methods=["GET"])
def get(name: str) -> dict:
	return projects.get(name)


@frappe.whitelist(methods=["GET"])
def options() -> list[dict]:
	projects._require_user()
	return projects.options()


@frappe.whitelist(methods=["POST"])
def create(
	project_name: str,
	description: str | None = None,
	start_date: str | None = None,
	end_date: str | None = None,
) -> dict:
	return projects.create(
		{"project_name": project_name, "description": description, "start_date": start_date, "end_date": end_date}
	)


@frappe.whitelist(methods=["POST"])
def update(
	name: str,
	project_name: str,
	description: str | None = None,
	start_date: str | None = None,
	end_date: str | None = None,
	status: str | None = None,
) -> dict:
	return projects.update(
		name,
		{
			"project_name": project_name,
			"description": description,
			"start_date": start_date,
			"end_date": end_date,
			"status": status,
		},
	)


@frappe.whitelist(methods=["POST"])
def set_status(name: str, status: str) -> dict:
	return projects.set_status(name, status)


@frappe.whitelist(methods=["POST"])
def remove(name: str) -> dict:
	return projects.remove(name)


@frappe.whitelist(methods=["POST"])
def set_link(kind: str, name: str, project: str | None = None) -> dict:
	return projects.set_link(kind, name, project)
