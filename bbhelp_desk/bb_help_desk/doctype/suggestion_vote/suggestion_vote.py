import frappe

from bbhelp_desk.doc_mixins import ImmutableLog


class SuggestionVote(ImmutableLog):
	pass


def on_doctype_update():
	# the database itself refuses a second vote by the same person
	frappe.db.add_unique("Suggestion Vote", ["suggestion", "user"], constraint_name="unique_suggestion_vote")
