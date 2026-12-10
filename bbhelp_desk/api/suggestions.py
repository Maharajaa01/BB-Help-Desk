"""Suggestion board endpoints. All rules live in bbhelp_desk.services.suggestions."""

import frappe

from bbhelp_desk.services import suggestions as svc


@frappe.whitelist(methods=["POST"])
def create(
	title: str,
	description: str,
	category: str,
	visibility: str = "All Staff",
	department: str | None = None,
	attachments: list | str | None = None,
	project: str | None = None,
) -> dict:
	return svc.create(
		{
			"title": title,
			"description": description,
			"category": category,
			"visibility": visibility,
			"department": department,
			"project": project,
		},
		attachments,
	)


@frappe.whitelist(methods=["GET"])
def list_suggestions(
	sort: str = "newest",
	scope: str = "all",
	status: str | None = None,
	category: str | None = None,
	department: str | None = None,
	search: str | None = None,
	date_from: str | None = None,
	date_to: str | None = None,
	start: int = 0,
	page_length: int = 20,
	project: str | None = None,
) -> dict:
	return svc.list_suggestions(
		sort, scope, status, category, department, search, date_from, date_to, start, page_length, project
	)


@frappe.whitelist(methods=["GET"])
def get(name: str) -> dict:
	return svc.get(name)


@frappe.whitelist(methods=["POST"])
def vote(name: str) -> dict:
	return svc.vote(name)


@frappe.whitelist(methods=["POST"])
def unvote(name: str) -> dict:
	return svc.unvote(name)


@frappe.whitelist(methods=["POST"])
def comment(name: str, content: str | None = None, attachments: list | str | None = None) -> dict:
	return svc.comment(name, content, attachments)


@frappe.whitelist(methods=["POST"])
def reopen(name: str, reason: str) -> dict:
	return svc.reopen(name, reason)


@frappe.whitelist(methods=["POST"])
def update_status(name: str, status: str, remarks: str | None = None) -> dict:
	return svc.update_status(name, status, remarks)


@frappe.whitelist(methods=["POST"])
def set_hidden(name: str, hidden: int, reason: str | None = None) -> dict:
	return svc.set_hidden(name, hidden, reason)


@frappe.whitelist(methods=["GET"])
def dashboard(
	category: str | None = None,
	department: str | None = None,
	status: str | None = None,
	date_from: str | None = None,
	date_to: str | None = None,
) -> dict:
	return svc.dashboard(category, department, status, date_from, date_to)
