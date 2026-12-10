"""Projects: who creates them, optional mapping of issues / ideas / tasks, visibility of lists."""

import frappe
from frappe.tests.utils import FrappeTestCase

from bbhelp_desk import permissions
from bbhelp_desk.constants import ROLE_MANAGER, ROLE_MD, ROLE_SENIOR_MANAGER, ROLE_STAFF, Priority, Visibility
from bbhelp_desk.services import issues, projects, suggestions, tasks
from bbhelp_desk.tests.test_permissions import as_user, make_user

DOMAIN = "bbhd.test"
DUE = "2026-12-01"
S1, S2 = f"pj.staff1@{DOMAIN}", f"pj.staff2@{DOMAIN}"
MGR, SENIOR, MD = f"pj.mgr@{DOMAIN}", f"pj.senior@{DOMAIN}", f"pj.md@{DOMAIN}"


class TestProjects(FrappeTestCase):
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
		frappe.local.bbhd_project_labels = {}
		frappe.db.savepoint("bbhd_pj")

	def tearDown(self):
		frappe.db.rollback(save_point="bbhd_pj")
		frappe.set_user("Administrator")
		permissions.clear_context_cache()
		frappe.local.bbhd_project_labels = {}

	def project(self, user=MGR, name="Science Lab Upgrade", **kw):
		return as_user(user, projects.create, {"project_name": name, **kw})

	def issue(self, user=S1, project=None, visibility=Visibility.MANAGEMENT):
		return as_user(
			user,
			issues.create_issue,
			{
				"subject": "Lab bench broken",
				"description": "The left bench wobbles.",
				"issue_type": "Complaint",
				"priority": Priority.NORMAL,
				"visibility": visibility,
				"project": project,
			},
		)

	def test_who_creates_and_edits(self):
		for boss in (MGR, SENIOR, MD):
			p = self.project(boss, f"Project of {boss}")
			self.assertEqual(p["status"], "Active")
			self.assertEqual(p["created_by"]["user"], boss)
		with self.assertRaises(frappe.PermissionError):
			self.project(S1, "Staff project")
		p = self.project(MGR, "Annual Day")
		with self.assertRaises(frappe.PermissionError):
			as_user(S1, projects.update, p["name"], {"project_name": "Renamed"})
		with self.assertRaises(frappe.PermissionError):
			as_user(S1, projects.set_status, p["name"], "Completed")
		# names are unique (ignoring extra spaces) and required
		with self.assertRaises(frappe.ValidationError):
			self.project(SENIOR, "  Annual   Day ")
		with self.assertRaises(frappe.ValidationError):
			self.project(SENIOR, "   ")
		with self.assertRaises(frappe.ValidationError):
			self.project(SENIOR, "Dates", start_date="2026-12-10", end_date="2026-12-01")

		renamed = as_user(SENIOR, projects.update, p["name"], {"project_name": "Annual Day 2026", "status": "On Hold"})
		self.assertEqual((renamed["project_name"], renamed["status"]), ("Annual Day 2026", "On Hold"))
		# everyone can see the list; only management may create
		listed = as_user(S1, projects.list_projects)
		self.assertIn(p["name"], [r["name"] for r in listed["rows"]])
		self.assertFalse(listed["can_create"])
		self.assertTrue(as_user(MGR, projects.list_projects)["can_create"])

	def test_project_is_optional_and_must_be_active(self):
		plain = self.issue()
		self.assertFalse(plain.project)
		p = self.project()
		mapped = self.issue(project=p["name"])
		self.assertEqual(mapped.project, p["name"])
		idea = as_user(S1, suggestions.create, {"title": "Better lab", "description": "More stools.", "project": p["name"]})
		self.assertEqual(frappe.db.get_value("Staff Suggestion", idea["name"], "project"), p["name"])
		task = as_user(MGR, tasks.add_task, "Order stools", S1, DUE, None, p["name"])
		self.assertEqual((task["project"], task["project_name"]), (p["name"], "Science Lab Upgrade"))
		bulk = as_user(S1, tasks.add_tasks, ["A", "B"], None, DUE, None, p["name"])
		self.assertEqual({r["project"] for r in bulk["rows"]}, {p["name"]})

		with self.assertRaises(frappe.ValidationError):
			self.issue(project="PRJ-NOPE")
		as_user(MGR, projects.set_status, p["name"], "Completed")
		with self.assertRaises(frappe.ValidationError):
			as_user(S1, tasks.add_task, "Late", None, DUE, None, p["name"])
		# a record keeps its (now completed) project when re-saved through set_link
		self.assertEqual(as_user(S1, projects.set_link, "issue", mapped.name, p["name"])["project"], p["name"])

	def test_lists_and_counts_follow_record_rules(self):
		p = self.project()
		shared = self.issue(S1, p["name"])
		secret = self.issue(S1, p["name"], Visibility.MD_ONLY)
		other = self.issue(S2, p["name"])
		as_user(S1, suggestions.create, {"title": "Shared idea", "description": "x", "project": p["name"]})
		as_user(
			S2,
			suggestions.create,
			{"title": "Private idea", "description": "y", "project": p["name"], "visibility": "Management Only"},
		)
		mine = as_user(S1, tasks.add_task, "My task", None, DUE, None, p["name"])
		theirs = as_user(S2, tasks.add_task, "Their task", None, DUE, None, p["name"])

		def issue_names(user):
			return {r.name for r in as_user(user, issues.list_issues, "all", project=p["name"], page_length=100)["rows"]}

		self.assertEqual(issue_names(S1), {shared.name, secret.name})
		self.assertEqual(issue_names(MGR), {shared.name, other.name})
		self.assertEqual(issue_names(MD), {shared.name, secret.name, other.name})

		def task_names(user):
			return {r["name"] for r in as_user(user, tasks.list_tasks, "project", project=p["name"])["rows"]}

		self.assertEqual(task_names(S1), {mine["name"]})
		self.assertEqual(task_names(MGR), {mine["name"], theirs["name"]})

		c = as_user(S1, projects.get, p["name"])["counts"]
		self.assertEqual((c["issues"]["total"], c["ideas"]["total"], c["tasks"]["total"]), (2, 1, 1))
		c = as_user(MD, projects.get, p["name"])["counts"]
		self.assertEqual((c["issues"]["total"], c["ideas"]["total"], c["tasks"]["total"]), (3, 2, 2))
		self.assertEqual(c["issues"]["groups"], {"open": 3, "awaiting": 0, "resolved": 0})
		ideas = as_user(S2, suggestions.list_suggestions, project=p["name"])["rows"]
		self.assertEqual({r["project_name"] for r in ideas}, {"Science Lab Upgrade"})

	def test_set_link_rules(self):
		p = self.project()
		issue = self.issue(S1)
		self.assertEqual(as_user(S1, projects.set_link, "issue", issue.name, p["name"])["project"], p["name"])
		# another staff member cannot even read it
		with self.assertRaises(frappe.PermissionError):
			as_user(S2, projects.set_link, "issue", issue.name, "")
		self.assertIsNone(as_user(MGR, projects.set_link, "issue", issue.name, "")["project"])
		self.assertFalse(frappe.db.get_value("Helpdesk Issue", issue.name, "project"))

		idea = as_user(S1, suggestions.create, {"title": "Idea", "description": "z"})
		with self.assertRaises(frappe.PermissionError):
			as_user(S2, projects.set_link, "idea", idea["name"], p["name"])
		as_user(MGR, projects.set_link, "idea", idea["name"], p["name"])
		self.assertEqual(frappe.db.get_value("Staff Suggestion", idea["name"], "project"), p["name"])

		task = as_user(S1, tasks.add_task, "Mine", None, DUE)
		with self.assertRaises(frappe.DoesNotExistError):
			as_user(S2, projects.set_link, "task", task["name"], p["name"])
		as_user(S1, projects.set_link, "task", task["name"], p["name"])
		self.assertEqual(frappe.db.get_value("Staff Task", task["name"], "project"), p["name"])

	def test_delete_only_when_empty(self):
		p = self.project(MGR)
		with self.assertRaises(frappe.PermissionError):
			as_user(SENIOR, projects.remove, p["name"])
		self.issue(project=p["name"])
		with self.assertRaises(frappe.ValidationError):
			as_user(MGR, projects.remove, p["name"])
		empty = self.project(MGR, "Empty one")
		as_user(MD, projects.remove, empty["name"])
		self.assertFalse(frappe.db.exists("Helpdesk Project", empty["name"]))
