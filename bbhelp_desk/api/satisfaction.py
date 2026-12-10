"""Satisfaction analytics endpoints. Rules live in bbhelp_desk.services.satisfaction."""

import frappe

from bbhelp_desk.services import satisfaction as svc


@frappe.whitelist(methods=["GET"])
def dashboard(department: str | None = None, date_from: str | None = None, date_to: str | None = None) -> dict:
	return svc.dashboard(department, date_from, date_to)


@frappe.whitelist(methods=["GET"])
def manager_performance(department: str | None = None, date_from: str | None = None, date_to: str | None = None) -> list:
	return svc.manager_performance(department, date_from, date_to)


@frappe.whitelist(methods=["GET"])
def my_feedback() -> dict:
	return svc.my_feedback()
