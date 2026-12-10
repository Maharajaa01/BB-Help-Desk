"""Issue endpoints for the /bbhelp app. Business logic lives in bbhelp_desk.services.issues."""

import frappe
from frappe import _

from bbhelp_desk.services import files, issues, workflow


@frappe.whitelist(methods=["POST"])
def create_issue(
	subject: str,
	description: str,
	issue_type: str,
	priority: str,
	visibility: str | None = None,
	department: str | None = None,
	helpdesk_class: str | None = None,
	attachments: list | str | None = None,
	project: str | None = None,
	app_name: str | None = None,
	request_type: str | None = None,
) -> dict:
	doc = issues.create_issue(
		{
			"subject": subject,
			"description": description,
			"issue_type": issue_type,
			"priority": priority,
			"visibility": visibility,
			"department": department,
			"helpdesk_class": helpdesk_class,
			"project": project,
			"app_name": app_name,
			"request_type": request_type,
		},
		attachments,
	)
	return {"name": doc.name, "status": doc.status}


@frappe.whitelist(methods=["GET"])
def list_issues(
	view: str = "mine",
	status: str | None = None,
	priority: str | None = None,
	issue_type: str | None = None,
	search: str | None = None,
	start: int = 0,
	page_length: int = 20,
	project: str | None = None,
	kind: str | None = None,
	app_name: str | None = None,
	request_type: str | None = None,
) -> dict:
	return issues.list_issues(
		view, status, priority, issue_type, search, start, page_length, project, kind, app_name, request_type
	)


@frappe.whitelist(methods=["GET"])
def my_summary() -> dict:
	return issues.my_summary()


@frappe.whitelist(methods=["GET"])
def get_issue(name: str) -> dict:
	return issues.get_issue(name)


@frappe.whitelist(methods=["POST"])
def add_comment(
	issue: str, content: str | None = None, attachments: list | str | None = None, internal: int = 0
) -> dict:
	return issues.add_comment(issue, content, attachments, internal=bool(int(internal or 0)))


@frappe.whitelist(methods=["POST"])
def upload(kind: str) -> dict:
	"""Stage one photo or voice note (multipart field ``file``). See services/files.py."""
	upload = frappe.request.files.get("file") if frappe.request else None
	if not upload:
		frappe.throw(_("No file received."))
	return files.stage_upload(upload.stream.read(files.MAX_BYTES.get(kind, 0) + 1), kind)


# ---------------------------------------------------------------------------- workflow actions
# Every action re-checks the caller's rights in services/workflow.py.
@frappe.whitelist(methods=["POST"])
def accept(name: str, note: str | None = None) -> dict:
	return workflow.accept(name, note)


@frappe.whitelist(methods=["POST"])
def assign(name: str, user: str, note: str | None = None) -> dict:
	return workflow.assign(name, user, note)


@frappe.whitelist(methods=["POST"])
def submit_solution(name: str, content: str | None = None, attachments: list | str | None = None) -> dict:
	return workflow.submit_solution(name, content, attachments)


@frappe.whitelist(methods=["POST"])
def close(name: str, note: str | None = None) -> dict:
	return workflow.close(name, note)


@frappe.whitelist(methods=["POST"])
def rate(name: str, rating: int, problem_solved: str | None = None, feedback: str | None = None) -> dict:
	return workflow.rate(name, rating, problem_solved, feedback)


@frappe.whitelist(methods=["POST"])
def review_idea(name: str, review_status: str, notes: str | None = None, close: int = 0) -> dict:
	return workflow.review_idea(name, review_status, notes, close)


@frappe.whitelist(methods=["POST"])
def confirm(
	name: str,
	rating: int | None = None,
	feedback: str | None = None,
	problem_solved: str | None = None,
	attachments: list | str | None = None,
) -> dict:
	return workflow.confirm(name, rating, feedback, problem_solved, attachments)


@frappe.whitelist(methods=["POST"])
def reopen(
	name: str,
	reason: str,
	rating: int | None = None,
	problem_solved: str | None = None,
	attachments: list | str | None = None,
) -> dict:
	return workflow.reopen(name, reason, rating, problem_solved, attachments)
