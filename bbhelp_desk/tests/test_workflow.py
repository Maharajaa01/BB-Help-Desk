"""Workflow actions, manager visibility, to-dos and password endpoints."""

import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.utils.password import update_password

from bbhelp_desk import permissions
from bbhelp_desk.api import account
from bbhelp_desk.constants import ISSUE, ROLE_MANAGER, ROLE_MD, ROLE_SENIOR_MANAGER, ROLE_STAFF, Priority, Status, Visibility
from bbhelp_desk.services import issues, todos, workflow
from bbhelp_desk.tests.test_permissions import as_user, make_user

DOMAIN = "bbhd.test"
STAFF1, STAFF2 = f"wf.staff1@{DOMAIN}", f"wf.staff2@{DOMAIN}"
MGR, SENIOR, MD = f"wf.manager@{DOMAIN}", f"wf.senior@{DOMAIN}", f"wf.md@{DOMAIN}"


def create(user, **kw):
	values = {
		"subject": "Whiteboard broken",
		"description": "The whiteboard in room 2 fell off the wall.",
		"issue_type": "Complaint",
		"priority": Priority.NORMAL,
		"visibility": Visibility.MANAGEMENT,
	}
	values.update(kw)
	return as_user(user, issues.create_issue, values).name


class TestWorkflow(FrappeTestCase):
	@classmethod
	def setUpClass(cls):
		cls.addClassCleanup(cls._clear)
		super().setUpClass()
		make_user(STAFF1, ROLE_STAFF)
		make_user(STAFF2, ROLE_STAFF)
		make_user(MGR, ROLE_STAFF, ROLE_MANAGER)
		make_user(SENIOR, ROLE_STAFF, ROLE_SENIOR_MANAGER)
		make_user(MD, ROLE_STAFF, ROLE_MD)
		frappe.db.set_single_value("Helpdesk Settings", "managers_see_all", 1)

	@classmethod
	def _clear(cls):
		frappe.clear_document_cache("Helpdesk Settings", "Helpdesk Settings")
		permissions.clear_context_cache()

	def setUp(self):
		permissions.clear_context_cache()
		frappe.db.savepoint("bbhd_wf")

	def tearDown(self):
		frappe.db.rollback(save_point="bbhd_wf")
		frappe.set_user("Administrator")
		permissions.clear_context_cache()

	def status(self, name):
		return frappe.db.get_value(ISSUE, name, "status")

	# ---------------------------------------------------------------- visibility
	def test_staff_never_see_each_others_issues(self):
		name = create(STAFF1)
		rows = as_user(STAFF2, issues.list_issues, "all")["rows"]
		self.assertNotIn(name, [r.name for r in rows])
		with self.assertRaises(frappe.PermissionError):
			as_user(STAFF2, issues.get_issue, name)

	def test_manager_sees_every_team_issue_but_not_md_only(self):
		shared = create(STAFF1)
		secret = create(STAFF1, visibility=Visibility.MD_ONLY)
		for user in (MGR, SENIOR):
			seen = [r.name for r in as_user(user, issues.list_issues, "all")["rows"]]
			self.assertIn(shared, seen)
			self.assertNotIn(secret, seen)
		self.assertIn(secret, [r.name for r in as_user(MD, issues.list_issues, "all")["rows"]])

	def test_erp_employee_user_permission_does_not_hide_issues(self):
		"""HRMS gives each employee a User Permission on their own Employee (all doctypes)."""
		emp1, emp2 = frappe.get_all("Employee", pluck="name", limit=2)
		name = create(STAFF1)
		frappe.db.set_value(ISSUE, name, "employee", emp1)
		frappe.get_doc(
			{"doctype": "User Permission", "user": MGR, "allow": "Employee", "for_value": emp2, "apply_to_all_doctypes": 1}
		).insert(ignore_permissions=True)
		frappe.clear_cache(user=MGR)
		self.assertIn(name, [r.name for r in as_user(MGR, issues.list_issues, "all")["rows"]])
		self.assertEqual(as_user(MGR, issues.get_issue, name)["name"], name)

	def test_scoped_manager_when_setting_off(self):
		frappe.db.set_single_value("Helpdesk Settings", "managers_see_all", 0)
		permissions.clear_context_cache()
		shared = create(STAFF1)
		self.assertNotIn(shared, [r.name for r in as_user(MGR, issues.list_issues, "all")["rows"]])

	# ---------------------------------------------------------------- full cycle
	def test_accept_solution_confirm(self):
		name = create(STAFF1)
		detail = as_user(MGR, issues.get_issue, name)
		self.assertIn("accept", detail["viewer"]["actions"])
		self.assertNotIn("confirm", detail["viewer"]["actions"])

		as_user(MGR, workflow.accept, name)
		doc = frappe.get_doc(ISSUE, name)
		self.assertEqual((doc.status, doc.accepted_by, doc.assigned_to), (Status.IN_PROGRESS, MGR, MGR))
		self.assertTrue(doc.acknowledged_at and doc.first_response_time is not None)

		with self.assertRaises(frappe.PermissionError):
			as_user(STAFF1, workflow.submit_solution, name, "I fixed it myself")
		as_user(MGR, workflow.submit_solution, name, "Fixed with new screws.")
		self.assertEqual(self.status(name), Status.SOLUTION_SUBMITTED)
		self.assertEqual(as_user(STAFF1, issues.get_issue, name)["solution"].content, "Fixed with new screws.")

		with self.assertRaises(frappe.PermissionError):
			as_user(MGR, workflow.confirm, name)  # only the reporter confirms
		as_user(STAFF1, workflow.confirm, name, 5, "Thanks!")
		doc.reload()
		self.assertEqual(doc.status, Status.RESOLVED)
		self.assertTrue(doc.resolved_at)
		fb = frappe.get_all("Helpdesk Feedback", filters={"issue": name}, fields=["verdict", "rating"])
		self.assertEqual(fb[0].verdict, "Solution OK")
		self.assertAlmostEqual(fb[0].rating, 1.0)

	def test_reopen_needs_reason_and_counts(self):
		name = create(STAFF1)
		as_user(SENIOR, workflow.submit_solution, name, "Done")
		with self.assertRaises(frappe.ValidationError):
			as_user(STAFF1, workflow.reopen, name, "  ")
		as_user(STAFF1, workflow.reopen, name, "Still loose")
		doc = frappe.get_doc(ISSUE, name)
		self.assertEqual((doc.status, doc.reopen_count), (Status.REOPENED, 1))
		self.assertIn("accept", as_user(MGR, issues.get_issue, name)["viewer"]["actions"])

	def test_other_staff_cannot_act(self):
		name = create(STAFF1)
		for fn, args in ((workflow.accept, ()), (workflow.confirm, ()), (workflow.reopen, ("x",))):
			with self.assertRaises(frappe.PermissionError):
				as_user(STAFF2, fn, name, *args)

	def test_md_only_stays_with_md(self):
		name = create(STAFF1, visibility=Visibility.MD_ONLY)
		for user in (MGR, SENIOR):
			with self.assertRaises(frappe.PermissionError):
				as_user(user, workflow.accept, name)
		detail = as_user(MD, issues.get_issue, name)
		self.assertTrue(all(a["user"] != MGR for a in detail["assignees"]))
		with self.assertRaises(frappe.PermissionError):
			as_user(MD, workflow.assign, name, SENIOR)
		as_user(MD, workflow.accept, name)
		self.assertEqual(self.status(name), Status.IN_PROGRESS)

	def test_assign(self):
		name = create(STAFF1)
		as_user(SENIOR, workflow.assign, name, MGR, "Please check")
		self.assertEqual(frappe.db.get_value(ISSUE, name, "assigned_to"), MGR)
		as_user(SENIOR, workflow.assign, name, SENIOR)
		active = frappe.get_all("Helpdesk Assignment", filters={"issue": name, "is_active": 1}, pluck="assigned_to")
		self.assertEqual(active, [SENIOR])

	def test_assign_to_staff(self):
		name = create(STAFF1)
		with self.assertRaises(frappe.PermissionError):
			as_user(STAFF2, issues.get_issue, name)
		self.assertIn(STAFF2, [u.user for u in as_user(MGR, workflow.assignable_users, frappe.get_doc(ISSUE, name))])
		as_user(MGR, workflow.assign, name, STAFF2, "Please fix")
		detail = as_user(STAFF2, issues.get_issue, name)
		actions = detail["viewer"]["actions"]
		self.assertIn("close", actions)
		self.assertNotIn("assign", actions)
		self.assertIn(name, [r.name for r in as_user(STAFF2, issues.list_issues, "assigned")["rows"]])
		with self.assertRaises(frappe.PermissionError):
			as_user(STAFF2, workflow.assign, name, MGR)  # staff cannot hand it on
		as_user(MGR, workflow.assign, name, SENIOR)
		with self.assertRaises(frappe.PermissionError):
			as_user(STAFF2, issues.get_issue, name)  # access ends with the assignment

	def test_idea_review_and_close(self):
		name = create(STAFF1, priority=Priority.IDEA, issue_type="Suggestion")
		as_user(MGR, workflow.review_idea, name, "Planned", "Next term")
		doc = frappe.get_doc(ISSUE, name)
		self.assertEqual((doc.review_status, doc.status), ("Planned", Status.RECEIVED))
		as_user(MGR, workflow.review_idea, name, "Implemented", None, 1)
		self.assertEqual(self.status(name), Status.RESOLVED)
		with self.assertRaises(frappe.ValidationError):
			as_user(MGR, workflow.review_idea, create(STAFF1), "Planned")  # not an idea

	def test_team_summary_for_managers_only(self):
		create(STAFF1, priority=Priority.URGENT)
		self.assertNotIn("team", as_user(STAFF2, issues.my_summary))
		team = as_user(MGR, issues.my_summary)["team"]
		self.assertGreaterEqual(team["by_status"][Status.RECEIVED], 1)
		self.assertEqual(team["waiting"][0].priority, Priority.URGENT)

	# ---------------------------------------------------------------- chat: close / reopen / rate
	def alerts(self, user, name):
		return frappe.get_all("Notification Log", filters={"for_user": user, "document_name": name}, pluck="subject")

	def test_close_reopen_and_rate(self):
		name = create(STAFF1)
		with self.assertRaises(frappe.PermissionError):
			as_user(STAFF1, workflow.close, name)
		as_user(MGR, workflow.close, name, "Replaced the bracket")
		doc = frappe.get_doc(ISSUE, name)
		self.assertEqual(doc.status, Status.RESOLVED)
		self.assertTrue(doc.resolved_at and doc.accepted_by == MGR and doc.assigned_to == MGR)
		self.assertTrue(any("was closed" in s for s in self.alerts(STAFF1, name)))
		with self.assertRaises(frappe.ValidationError):
			as_user(MGR, workflow.close, name)

		detail = as_user(STAFF1, issues.get_issue, name)
		self.assertEqual(set(detail["viewer"]["actions"]), {"reopen", "rate"})
		self.assertFalse(detail["viewer"]["can_comment"])
		self.assertTrue(detail["closed_by"])
		with self.assertRaises(frappe.ValidationError):
			as_user(STAFF1, issues.add_comment, name, "hello?")
		as_user(MGR, issues.add_comment, name, "internal note", None, True)  # remarks still allowed

		with self.assertRaises(frappe.PermissionError):
			as_user(STAFF2, workflow.rate, name, 4)
		as_user(STAFF1, workflow.rate, name, 4)
		self.assertEqual(frappe.db.get_value("Helpdesk Feedback", {"issue": name}, "score"), 4)
		with self.assertRaises(frappe.ValidationError):
			as_user(STAFF1, workflow.rate, name, 5)  # once per cycle
		self.assertNotIn("rate", as_user(STAFF1, issues.get_issue, name)["viewer"]["actions"])

		as_user(STAFF1, workflow.reopen, name, "It fell again")
		self.assertEqual(self.status(name), Status.REOPENED)
		as_user(MGR, issues.add_comment, name, "Coming now")
		as_user(MGR, workflow.close, name)  # Reopened -> Resolved
		self.assertEqual(self.status(name), Status.RESOLVED)
		self.assertIn("rate", as_user(STAFF1, issues.get_issue, name)["viewer"]["actions"])  # new cycle

	def test_plain_save_still_cannot_skip_confirmation(self):
		doc = frappe.get_doc(ISSUE, create(STAFF1))
		doc.status = Status.RESOLVED
		doc.flags.via_service = True
		with self.assertRaises(frappe.ValidationError):
			doc.save(ignore_permissions=True)

	def test_chat_messages_notify_the_other_side(self):
		name = create(STAFF1)
		as_user(SENIOR, workflow.assign, name, MGR)
		as_user(STAFF1, issues.add_comment, name, "Any update?")
		self.assertEqual(sum("sent a message" in s for s in self.alerts(MGR, name)), 1)
		as_user(MGR, issues.add_comment, name, "On my way")
		self.assertTrue(any("sent a message" in s for s in self.alerts(STAFF1, name)))
		before = len(self.alerts(STAFF1, name))
		as_user(MGR, issues.add_comment, name, "vendor is slow", None, True)  # internal: reporter not told
		self.assertEqual(len(self.alerts(STAFF1, name)), before)

	# ---------------------------------------------------------------- to-dos
	def test_todos(self):
		mine = as_user(STAFF1, todos.add_todo, "Bring <b>chalk</b>", "2026-12-01", "High")
		self.assertEqual(mine["text"], "Bring <b>chalk</b>")  # stored escaped, returned as text
		self.assertNotIn("<b>", frappe.db.get_value("ToDo", mine["name"], "description").replace("&lt;b&gt;", ""))
		self.assertEqual([r["name"] for r in as_user(STAFF1, todos.list_todos)["rows"]], [mine["name"]])
		self.assertEqual(as_user(STAFF2, todos.list_todos)["rows"], [])
		with self.assertRaises(frappe.DoesNotExistError):
			as_user(STAFF2, todos.set_done, mine["name"], 1)

		with self.assertRaises(frappe.PermissionError):
			as_user(STAFF1, todos.add_todo, "Do my work", allocated_to=STAFF2)
		given = as_user(MGR, todos.add_todo, "Prepare report", allocated_to=STAFF2)
		self.assertIsNone(frappe.db.get_value("ToDo", given["name"], "date"))  # no date chosen -> none stored
		self.assertEqual(as_user(MGR, todos.list_todos, "given")["rows"][0]["name"], given["name"])
		as_user(STAFF2, todos.set_done, given["name"], 1)
		self.assertEqual(frappe.db.get_value("ToDo", given["name"], "status"), "Closed")
		with self.assertRaises(frappe.PermissionError):
			as_user(STAFF2, todos.remove, given["name"])
		as_user(MGR, todos.remove, given["name"])

	def test_bulk_todos(self):
		rows = as_user(STAFF1, todos.add_todos, ["Call parents", "Update <b>register</b>"], None, "High")["rows"]
		self.assertEqual([r["text"] for r in rows], ["Call parents", "Update <b>register</b>"])
		self.assertTrue(all(r["mine"] and r["priority"] == "High" and r["date"] is None for r in rows))
		self.assertTrue(all(frappe.db.get_value("ToDo", r["name"], "date") is None for r in rows))
		with self.assertRaises(frappe.PermissionError):
			as_user(STAFF1, todos.add_todos, ["A", "B"], allocated_to=STAFF2)
		before = frappe.db.count("ToDo")
		for bad in ([], ["A", ""], ["t"] * (todos.MAX_BULK + 1)):
			with self.assertRaises(frappe.ValidationError):
				as_user(MGR, todos.add_todos, bad, allocated_to=STAFF2)
		self.assertEqual(frappe.db.count("ToDo"), before)
		given = as_user(MGR, todos.add_todos, '["Prepare report", "Check fees"]', "2026-12-01", allocated_to=STAFF2)["rows"]
		self.assertEqual(len(given), 2)
		self.assertTrue(all(r["allocated_to"]["user"] == STAFF2 and str(r["date"]) == "2026-12-01" for r in given))

	def test_only_md_can_assign_to_md(self):
		# to-dos: the MD gives to everyone, managers and senior managers to everyone but the MD
		md_people = [p.user for p in as_user(MD, todos.people)]
		self.assertTrue({STAFF1, MGR, SENIOR} <= set(md_people))
		for user in (MGR, SENIOR):
			people = [p.user for p in as_user(user, todos.people)]
			self.assertIn(STAFF1, people)
			self.assertNotIn(MD, people)
			with self.assertRaises(frappe.PermissionError):
				as_user(user, todos.add_todo, "Sign this", allocated_to=MD)
			as_user(user, todos.add_todo, "Help out", allocated_to=STAFF1)
		as_user(SENIOR, todos.add_todo, "Review", allocated_to=MGR)
		as_user(MGR, todos.add_todo, "Review", allocated_to=SENIOR)
		as_user(MD, todos.add_todo, "Plan", allocated_to=STAFF1)

		# issues: same rule for management assignees
		name = create(STAFF1)
		for user in (MGR, SENIOR):
			doc = frappe.get_doc(ISSUE, name)
			self.assertNotIn(MD, [u.user for u in as_user(user, workflow.assignable_users, doc)])
			with self.assertRaises(frappe.PermissionError):
				as_user(user, workflow.assign, name, MD)
		as_user(MD, workflow.assign, name, MGR)
		as_user(MGR, workflow.assign, name, SENIOR)
		self.assertIn(MD, [u.user for u in as_user(MD, workflow.assignable_users, frappe.get_doc(ISSUE, name))])

	def test_todo_issue_link_rules(self):
		secret = create(STAFF1, visibility=Visibility.MD_ONLY)
		shared = create(STAFF1)
		with self.assertRaises(frappe.ValidationError):
			as_user(STAFF2, todos.add_todo, "Look", issue=shared)  # cannot read it
		with self.assertRaises(frappe.PermissionError):
			as_user(MD, todos.add_todo, "Look", allocated_to=MGR, issue=secret)
		row = as_user(MGR, todos.add_todo, "Fix board", allocated_to=STAFF2, issue=shared)
		self.assertEqual(row["issue"], shared)
		# STAFF2 cannot read the issue, so the link is hidden from them
		self.assertIsNone(as_user(STAFF2, todos.list_todos)["rows"][0]["issue"])

	# ---------------------------------------------------------------- passwords
	def test_change_password(self):
		update_password(STAFF1, "Old-pass-9921x")
		with self.assertRaises(frappe.AuthenticationError):
			as_user(STAFF1, account.change_password, "wrong", "Brand-new-77xq")
		with self.assertRaises(frappe.ValidationError):
			as_user(STAFF1, account.change_password, "Old-pass-9921x", "123")
		as_user(STAFF1, account.change_password, "Old-pass-9921x", "Brand-new-77xq-K")
		from frappe.utils.password import check_password

		self.assertEqual(check_password(STAFF1, "Brand-new-77xq-K"), STAFF1)

	def test_md_reset_password(self):
		with self.assertRaises(frappe.PermissionError):
			as_user(SENIOR, account.reset_user_password, STAFF1)
		users = [u.user for u in as_user(MD, account.resettable_users)]
		self.assertIn(STAFF1, users)
		self.assertNotIn(MD, users)
		self.assertNotIn("Administrator", users)
		out = as_user(MD, account.reset_user_password, STAFF1)
		from frappe.utils.password import check_password

		self.assertEqual(check_password(STAFF1, out["temporary_password"]), STAFF1)
