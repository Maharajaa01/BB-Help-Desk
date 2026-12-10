""""Software Developer" visibility: only the MD can choose it; the MD and Software Developers see it."""

import frappe
from frappe.tests.utils import FrappeTestCase

from bbhelp_desk import permissions
from bbhelp_desk.constants import DEVELOPER_DESIGNATION, ISSUE, ROLE_MANAGER, ROLE_MD, ROLE_SENIOR_MANAGER, ROLE_STAFF, Visibility
from bbhelp_desk.services import issues, notify, workflow
from bbhelp_desk.tests.test_permissions import as_user, make_user, new_issue

DOMAIN = "bbhd.test"
DEV, STAFF, MGR, SENIOR, MD = (f"{u}@{DOMAIN}" for u in ("dev", "dstaff", "dmgr", "dsenior", "dmd"))


class TestDeveloperShare(FrappeTestCase):
	@classmethod
	def setUpClass(cls):
		cls.addClassCleanup(permissions.clear_context_cache)
		super().setUpClass()
		make_user(DEV, ROLE_STAFF)
		make_user(STAFF, ROLE_STAFF)
		make_user(MGR, ROLE_STAFF, ROLE_MANAGER)
		make_user(SENIOR, ROLE_STAFF, ROLE_SENIOR_MANAGER)
		make_user(MD, ROLE_STAFF, ROLE_MD)
		free = frappe.get_all("Employee", filters={"user_id": ["is", "not set"]}, pluck="name", limit=2)
		frappe.db.set_value("Employee", free[0], {"user_id": DEV, "designation": DEVELOPER_DESIGNATION, "status": "Active"})
		frappe.db.set_value("Employee", free[1], {"user_id": STAFF, "designation": None, "status": "Active"})

	def setUp(self):
		permissions.clear_context_cache()
		frappe.db.savepoint("bbhd_dev")

	def tearDown(self):
		frappe.db.rollback(save_point="bbhd_dev")
		permissions.clear_context_cache()

	def visible(self, user):
		return set(as_user(user, frappe.get_list, ISSUE, filters={"name": ["in", self.names]}, pluck="name"))

	def test_only_md_can_share_with_developer(self):
		for user in (STAFF, MGR, SENIOR, DEV):
			with self.assertRaises(frappe.PermissionError):
				new_issue(user, visibility=Visibility.DEVELOPER)
		new_issue(MD, visibility=Visibility.DEVELOPER)

	def test_md_and_developer_see_it_managers_do_not(self):
		doc = new_issue(MD, visibility=Visibility.DEVELOPER)
		other = new_issue(STAFF)
		self.names = [doc.name, other.name]
		self.assertIn(doc.name, self.visible(MD))
		self.assertIn(doc.name, self.visible(DEV))
		for user in (STAFF, MGR, SENIOR):
			self.assertNotIn(doc.name, self.visible(user))
		self.assertNotIn(other.name, self.visible(DEV))  # a plain staff report stays hidden from the developer
		# the Python mirror agrees with the SQL
		for user in (MD, DEV, STAFF, MGR, SENIOR):
			self.assertEqual(permissions.can_read_issue(doc, user), doc.name in self.visible(user), user)

	def test_developer_handles_and_is_notified(self):
		doc = new_issue(MD, visibility=Visibility.DEVELOPER)
		# the live site has its own MD/developer too, so compare only our test users
		ours = {DEV, STAFF, MGR, SENIOR, MD}
		self.assertEqual(set(notify.management_users(doc)) & ours, {MD, DEV})
		self.assertEqual({u.user for u in as_user(MD, workflow.assignable_users, doc)} & ours, {MD, DEV})
		self.assertIn("accept", as_user(DEV, workflow.available_actions, doc))
		as_user(MD, workflow.assign, doc.name, DEV)
		with self.assertRaises(frappe.PermissionError):
			as_user(MD, workflow.assign, doc.name, MGR)
		rows = as_user(DEV, issues.list_issues, "assigned")["rows"]
		self.assertIn(doc.name, [r.name for r in rows])

	def test_unassigned_shared_issue_shows_in_developer_assigned_view(self):
		doc = new_issue(MD, visibility=Visibility.DEVELOPER)
		self.assertIn(doc.name, [r.name for r in as_user(DEV, issues.list_issues, "assigned")["rows"]])
		self.assertNotIn(doc.name, [r.name for r in as_user(STAFF, issues.list_issues, "assigned")["rows"]])
