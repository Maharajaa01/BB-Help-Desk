"""Task management: who may assign, who sees what, designation board and phone numbers."""

import frappe
from frappe.tests.utils import FrappeTestCase

from bbhelp_desk import permissions
from bbhelp_desk.constants import ROLE_MANAGER, ROLE_MD, ROLE_SENIOR_MANAGER, ROLE_STAFF
from bbhelp_desk.services import tasks
from bbhelp_desk.tests.test_permissions import as_user, make_user

DOMAIN = "bbhd.test"
DUE = "2026-12-01"
S1, S2 = f"tk.staff1@{DOMAIN}", f"tk.staff2@{DOMAIN}"
MGR, SENIOR, MD = f"tk.mgr@{DOMAIN}", f"tk.senior@{DOMAIN}", f"tk.md@{DOMAIN}"


class TestTasks(FrappeTestCase):
	@classmethod
	def setUpClass(cls):
		cls.addClassCleanup(permissions.clear_context_cache)
		super().setUpClass()
		for u in (S1, S2):
			make_user(u, ROLE_STAFF)
		make_user(MGR, ROLE_STAFF, ROLE_MANAGER)
		make_user(SENIOR, ROLE_STAFF, ROLE_SENIOR_MANAGER)
		make_user(MD, ROLE_STAFF, ROLE_MD)

	def setUp(self):
		permissions.clear_context_cache()
		frappe.db.savepoint("bbhd_tk")

	def tearDown(self):
		frappe.db.rollback(save_point="bbhd_tk")
		frappe.set_user("Administrator")
		permissions.clear_context_cache()

	def employ(self, user, designation, phone=None):
		emp = frappe.get_all("Employee", filters={"user_id": ["is", "not set"]}, pluck="name", limit=1)[0]
		frappe.db.set_value(
			"Employee", emp, {"user_id": user, "designation": designation, "status": "Active", "cell_number": phone}
		)

	def names(self, user, *args):
		return [r["name"] for r in as_user(user, tasks.list_tasks, *args)["rows"]]

	def test_staff_no_doctype_access(self):
		self.assertFalse(frappe.has_permission("Staff Task", "read", user=S1))
		self.assertFalse(frappe.has_permission("Staff Task", "read", user=MGR))

	def test_own_task_and_who_can_assign(self):
		own = as_user(S1, tasks.add_task, "Clean the lab <b>today</b>", None, "2026-12-01")
		self.assertEqual(own["title"], "Clean the lab <b>today</b>")
		self.assertTrue(own["own"] and own["mine"] and own["can_update"] and own["can_remove"])
		self.assertEqual(own["status"], "Pending")
		self.assertEqual(self.names(S1), [own["name"]])
		self.assertEqual(self.names(S2), [])

		with self.assertRaises(frappe.PermissionError):
			as_user(S1, tasks.add_task, "Do my work", S2, DUE)
		with self.assertRaises(frappe.PermissionError):
			as_user(S1, tasks.people)
		with self.assertRaises(frappe.ValidationError):
			as_user(S1, tasks.add_task, "   ", None, DUE)
		# a deadline is mandatory, for one task and for a list
		before = frappe.db.count("Staff Task")
		for due in (None, ""):
			with self.assertRaises(frappe.ValidationError):
				as_user(S1, tasks.add_task, "No deadline", None, due)
			with self.assertRaises(frappe.ValidationError):
				as_user(S1, tasks.add_tasks, ["A", "B"], None, due)
		self.assertEqual(frappe.db.count("Staff Task"), before)
		# another employee cannot touch or even find it
		for fn, args in ((tasks.set_status, ("Completed",)), (tasks.remove, ())):
			with self.assertRaises(frappe.DoesNotExistError):
				as_user(S2, fn, own["name"], *args)

		for boss in (MGR, SENIOR, MD):
			given = as_user(boss, tasks.add_task, "Prepare the report", S2, DUE)
			self.assertEqual(given["assigned_by"]["user"], boss)
			self.assertIn(given["name"], self.names(S2))
			self.assertIn(given["name"], self.names(boss, "given"))
			self.assertNotIn(given["name"], self.names(boss, "mine"))

	def test_only_md_assigns_to_md(self):
		self.assertIn(MGR, [p.user for p in as_user(MD, tasks.people)])
		for boss in (MGR, SENIOR):
			self.assertNotIn(MD, [p.user for p in as_user(boss, tasks.people)])
			with self.assertRaises(frappe.PermissionError):
				as_user(boss, tasks.add_task, "Sign this", MD, DUE)
		# what the MD is working on is not on the managers' board
		private = as_user(MD, tasks.add_task, "Board meeting notes", None, DUE)
		self.assertNotIn(private["name"], self.names(MGR, "mine") + self.names(MGR, "designation", "active", None))
		self.assertIn(private["name"], self.names(MD, "designation", "active", None))
		with self.assertRaises(frappe.DoesNotExistError):
			as_user(SENIOR, tasks.set_status, private["name"], "Completed")

	def test_status_flow_and_notifications(self):
		t = as_user(MGR, tasks.add_task, "Stock count", S1, DUE)["name"]
		subjects = lambda u: frappe.get_all(  # noqa: E731
			"Notification Log", filters={"for_user": u, "document_type": "Staff Task"}, pluck="subject"
		)
		self.assertTrue(any("gave you a task" in s for s in subjects(S1)))

		self.assertEqual(as_user(S1, tasks.set_status, t, "In Progress")["status"], "In Progress")
		self.assertTrue(any("started a task" in s for s in subjects(MGR)))
		with self.assertRaises(frappe.ValidationError):
			as_user(S1, tasks.set_status, t, "Cancelled")
		# a manager who did not give the task can see it but not change it; the MD can
		with self.assertRaises(frappe.PermissionError):
			as_user(SENIOR, tasks.set_status, t, "Completed")
		with self.assertRaises(frappe.PermissionError):
			as_user(S1, tasks.remove, t)

		# the MD's tasks are completed by the worker directly
		md_task = as_user(MD, tasks.add_task, "Plan the event", S1, DUE)
		self.assertFalse(md_task["needs_closure"])
		self.assertEqual(as_user(S1, tasks.set_status, md_task["name"], "Completed")["status"], "Completed")
		self.assertTrue(frappe.db.get_value("Staff Task", md_task["name"], "completed_at"))
		self.assertIn(md_task["name"], self.names(S1, "mine", "completed"))
		as_user(MD, tasks.set_status, md_task["name"], "Pending")
		self.assertIsNone(frappe.db.get_value("Staff Task", md_task["name"], "completed_at"))
		as_user(MGR, tasks.set_status, t, "Completed")
		as_user(MGR, tasks.remove, t)
		self.assertFalse(frappe.db.exists("Staff Task", t))

	def test_manager_closes_given_task(self):
		subjects = lambda u: frappe.get_all(  # noqa: E731
			"Notification Log", filters={"for_user": u, "document_type": "Staff Task"}, pluck="subject"
		)
		for boss in (MGR, SENIOR):
			t = as_user(boss, tasks.add_task, "Count the stock", S1, DUE)
			self.assertTrue(t["needs_closure"])
			self.assertTrue(t["can_close"])
			worker_row = next(r for r in as_user(S1, tasks.list_tasks)["rows"] if r["name"] == t["name"])
			self.assertTrue(worker_row["can_update"])
			self.assertFalse(worker_row["can_close"])

			# the worker's "Done" leaves it open, waiting for the giver
			self.assertEqual(as_user(S1, tasks.set_status, t["name"], "Completed")["status"], "Awaiting Closure")
			self.assertIsNone(frappe.db.get_value("Staff Task", t["name"], "completed_at"))
			self.assertTrue(frappe.db.get_value("Staff Task", t["name"], "submitted_at"))
			self.assertIn(t["name"], self.names(S1))
			self.assertNotIn(t["name"], self.names(S1, "mine", "completed"))
			self.assertIn(t["name"], self.names(boss, "given"))
			self.assertEqual(as_user(boss, tasks.board)["counts"]["to_close"], 1)
			self.assertTrue(any("Please check and close it" in x for x in subjects(boss)))

			# the giver sends it back, the worker finishes again, the giver closes it
			self.assertEqual(as_user(boss, tasks.set_status, t["name"], "In Progress")["status"], "In Progress")
			self.assertTrue(any("sent a task back" in x for x in subjects(S1)))
			as_user(S1, tasks.set_status, t["name"], "Completed")
			with self.assertRaises(frappe.ValidationError):
				as_user(boss, tasks.set_status, t["name"], "Awaiting Closure")
			self.assertEqual(as_user(boss, tasks.set_status, t["name"], "Completed")["status"], "Completed")
			self.assertTrue(frappe.db.get_value("Staff Task", t["name"], "completed_at"))
			self.assertIn(t["name"], self.names(S1, "mine", "completed"))
			self.assertEqual(as_user(boss, tasks.board)["counts"]["to_close"], 0)
			self.assertTrue(any("closed a task" in x for x in subjects(S1)))

			# once closed, only the giver (or the MD) reopens it
			done_row = next(r for r in as_user(S1, tasks.list_tasks, "mine", "completed")["rows"] if r["name"] == t["name"])
			self.assertFalse(done_row["can_update"])
			with self.assertRaises(frappe.PermissionError):
				as_user(S1, tasks.set_status, t["name"], "Pending")

		# the MD can close a manager's task; own tasks are completed directly
		t = as_user(MGR, tasks.add_task, "Fix the fan", S2, DUE)["name"]
		as_user(S2, tasks.set_status, t, "Completed")
		self.assertEqual(as_user(MD, tasks.set_status, t, "Completed")["status"], "Completed")
		own = as_user(MGR, tasks.add_task, "My own", None, DUE)
		self.assertFalse(own["needs_closure"])
		self.assertEqual(as_user(MGR, tasks.set_status, own["name"], "Completed")["status"], "Completed")
		# a staff member's own task asking for "Awaiting Closure" just completes
		mine = as_user(S1, tasks.add_task, "Mine", None, DUE)["name"]
		self.assertEqual(as_user(S1, tasks.set_status, mine, "Awaiting Closure")["status"], "Completed")

	def test_designation_board_and_phones(self):
		d1, d2 = frappe.get_all("Designation", pluck="name", limit=2)
		self.employ(S1, d1, "+91 98765-43210")
		self.employ(MGR, d2, "9000000001")
		a = as_user(MGR, tasks.add_task, "Arrange chairs", S1, "2020-01-01")["name"]
		b = as_user(S1, tasks.add_task, "Own work", None, DUE)["name"]
		c = as_user(MGR, tasks.add_task, "Manager's own", None, DUE)["name"]
		as_user(S1, tasks.set_status, b, "In Progress")

		with self.assertRaises(frappe.PermissionError):
			as_user(S1, tasks.list_tasks, "designation", "active", d1)
		self.assertEqual(as_user(S1, tasks.board)["designations"], [])
		self.assertEqual(as_user(S1, tasks.board)["counts"], {"mine": 2, "given": 0, "to_close": 0})

		board = {r["designation"]: r for r in as_user(SENIOR, tasks.board)["designations"]}
		self.assertEqual((board[d1]["pending"], board[d1]["in_progress"], board[d1]["active"]), (1, 1, 2))
		self.assertEqual(board[d1]["overdue"], 1)
		self.assertEqual(board[d2]["active"], 1)
		self.assertEqual(set(self.names(SENIOR, "designation", "active", d1)), {a, b})
		self.assertEqual(self.names(SENIOR, "designation", "active", d2), [c])

		row = next(r for r in as_user(SENIOR, tasks.list_tasks, "designation", "active", d1)["rows"] if r["name"] == a)
		self.assertEqual(row["assigned_to"]["phone"], "+919876543210")
		self.assertEqual(row["assigned_by"]["phone"], "9000000001")
		self.assertTrue(row["overdue"])
		self.assertFalse(row["can_update"])
		# the worker sees the giver's number, never a call button for themselves
		mine = next(r for r in as_user(S1, tasks.list_tasks)["rows"] if r["name"] == a)
		self.assertIsNone(mine["assigned_to"]["phone"])
		self.assertEqual(mine["assigned_by"]["phone"], "9000000001")

	def test_bulk_add(self):
		mine = as_user(S1, tasks.add_tasks, ["Clean lab", "Order chalk", "Fix fan"], None, "2026-12-01")["rows"]
		self.assertEqual([t["title"] for t in mine], ["Clean lab", "Order chalk", "Fix fan"])
		self.assertTrue(all(t["mine"] and t["own"] and str(t["due_date"]) == "2026-12-01" for t in mine))
		self.assertEqual(sorted(self.names(S1)), sorted(t["name"] for t in mine))

		# a JSON string works too (form-encoded requests)
		self.assertEqual(len(as_user(S1, tasks.add_tasks, '["One", "Two"]', None, DUE)["rows"]), 2)

		# staff cannot give, the MD rule holds, and one bad item stops the whole lot
		with self.assertRaises(frappe.PermissionError):
			as_user(S1, tasks.add_tasks, ["A", "B"], S2, DUE)
		with self.assertRaises(frappe.PermissionError):
			as_user(MGR, tasks.add_tasks, ["A", "B"], MD, DUE)
		before = frappe.db.count("Staff Task")
		for bad in ([], ["A", "  "], ["A", "x" * (tasks.MAX_TITLE + 1)], ["t"] * (tasks.MAX_BULK + 1), "not json"):
			with self.assertRaises(Exception):
				as_user(MGR, tasks.add_tasks, bad, S2, DUE)
		self.assertEqual(frappe.db.count("Staff Task"), before)

		# a manager gives several: one notification, not one per task
		given = as_user(MGR, tasks.add_tasks, ["Prepare report", "Call parents"], S2, DUE)["rows"]
		self.assertTrue(all(t["assigned_by"]["user"] == MGR and not t["mine"] for t in given))
		alerts = frappe.get_all("Notification Log", filters={"for_user": S2, "document_type": "Staff Task"}, pluck="subject")
		self.assertEqual(len(alerts), 1)
		self.assertIn("2 tasks", alerts[0])

	def test_given_by(self):
		own = as_user(S1, tasks.add_task, "Own work", None, DUE)
		self.assertEqual(own["given_by"], "Self")
		told = as_user(S1, tasks.add_task, "MD asked for this", None, DUE, "MD")
		self.assertEqual(told["given_by"], "MD")
		self.assertEqual(as_user(S1, tasks.add_tasks, ["A", "B"], None, DUE, "Senior Manager")["rows"][0]["given_by"], "Senior Manager")
		with self.assertRaises(frappe.ValidationError):
			as_user(S1, tasks.add_task, "Bad", None, DUE, "Principal")

		# giving a task: defaults to the giver's level; "Self" makes no sense for someone else
		self.assertEqual(as_user(MGR, tasks.add_task, "Count stock", S1, DUE)["given_by"], "Manager")
		self.assertEqual(as_user(SENIOR, tasks.add_task, "Audit", S1, DUE)["given_by"], "Senior Manager")
		self.assertEqual(as_user(MD, tasks.add_task, "Plan", S1, DUE)["given_by"], "MD")
		self.assertEqual(as_user(MGR, tasks.add_task, "From the MD", S1, DUE, "MD")["given_by"], "MD")
		with self.assertRaises(frappe.ValidationError):
			as_user(MGR, tasks.add_task, "Bad", S1, DUE, "Self")
		self.assertEqual(frappe.db.get_value("Staff Task", told["name"], "given_by"), "MD")

	def test_it_team_tasks_md_only(self):
		dept = frappe.get_all("Department", filters={"department_name": "IT Team"}, pluck="name", limit=1)
		if not dept:
			self.skipTest("no IT Team department on this site")
		desig = frappe.get_all("Designation", pluck="name", limit=1)[0]
		self.employ(S1, desig)
		frappe.db.set_value("Employee", {"user_id": S1}, "department", dept[0])
		permissions.clear_context_cache()

		given = as_user(MGR, tasks.add_task, "Fix the server", S1, DUE)
		own = as_user(S1, tasks.add_task, "Update the app", None, DUE)["name"]
		self.assertEqual(frappe.db.get_value("Staff Task", own, "department"), dept[0])
		other = as_user(MGR, tasks.add_task, "Arrange chairs", S2, DUE)["name"]

		# the worker and the giver still have it in their own lists
		self.assertEqual(set(self.names(S1)), {given["name"], own})
		self.assertIn(given["name"], self.names(MGR, "given"))

		# no other manager reaches IT Team tasks: board, people, task list, photo, single task
		for boss in (MGR, SENIOR):
			board = {r["designation"]: r for r in as_user(boss, tasks.board)["designations"]}
			self.assertEqual(board.get(desig, {}).get("active", 0), 0)
			self.assertNotIn(S1, [p["user"] for p in as_user(boss, tasks.designation_people, desig)["people"]])
			self.assertEqual(self.names(boss, "designation", "active", desig), [])
			# tasks of people without an employee record are still on the board
			self.assertIn(other, self.names(boss, "designation", "active", None))
		with self.assertRaises(frappe.DoesNotExistError):
			as_user(SENIOR, tasks.set_status, own, "Completed")

		# the MD sees them all
		board = {r["designation"]: r for r in as_user(MD, tasks.board)["designations"]}
		self.assertEqual(board[desig]["active"], 2)
		self.assertEqual(set(self.names(MD, "designation", "active", desig)), {given["name"], own})
		self.assertIn(S1, [p["user"] for p in as_user(MD, tasks.designation_people, desig)["people"]])
