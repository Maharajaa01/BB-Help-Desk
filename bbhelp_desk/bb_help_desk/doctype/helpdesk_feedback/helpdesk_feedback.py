import frappe

from bbhelp_desk.doc_mixins import ImmutableLog


class HelpdeskFeedback(ImmutableLog):
	pass


def on_doctype_update():
	# one final satisfaction response per issue per resolution cycle
	frappe.db.add_unique("Helpdesk Feedback", ["issue", "cycle"], constraint_name="unique_issue_cycle")
