"""Report App Issue: any staff member can report an app issue or request a feature; it goes to
the Software Developer(s) and the MD, never to managers."""

import frappe
from frappe.tests.utils import FrappeTestCase

from bbhelp_desk import permissions
from bbhelp_desk.constants import (
	DEVELOPER_DESIGNATION,
	ISSUE,
	ROLE_MANAGER,
	ROLE_MD,
	ROLE_SENIOR_MANAGER,
	ROLE_STAFF,
	Priority,
	RequestType,
	ReviewStatus,
	Visibility,
)
from bbhelp_desk.services import issues, notify, workflow
from bbhelp_desk.tests.test_permissions import as_user, make_user

DOMAIN = "bbhd.test"
DEV, STAFF, OTHER, MGR, SENIOR, MD = (f"{u}@{DOMAIN}" for u in ("adev", "astaff", "aother", "amgr", "asenior", "amd"))
OURS = {DEV, STAFF, OTHER, MGR, SENIOR, MD}


def report(user, app="Inventory", request_type=RequestType.ISSUE, **values):
	data = {
		"subject": "Stock count does not save",
		"description": "Saving the monthly count shows an error.",
		"app_name": app,
		"request_type": request_type,
		**values,
	}
	return as_user(user, issues.create_issue, data)


class TestAppIssues(FrappeTestCase):
	@classmethod
	def setUpClass(cls):
		cls.addClassCleanup(permissions.clear_context_cache)
		super().setUpClass()
		make_user(DEV, ROLE_STAFF)
		make_user(STAFF, ROLE_STAFF)
		make_user(OTHER, ROLE_STAFF)
		make_user(MGR, ROLE_STAFF, ROLE_MANAGER)
		make_user(SENIOR, ROLE_STAFF, ROLE_SENIOR_MANAGER)
		make_user(MD, ROLE_STAFF, ROLE_MD)
		free = frappe.get_all("Employee", filters={"user_id": ["is", "not set"]}, pluck="name", limit=2)
		frappe.db.set_value("Employee", free[0], {"user_id": DEV, "designation": DEVELOPER_DESIGNATION, "status": "Active"})
		frappe.db.set_value("Employee", free[1], {"user_id": STAFF, "designation": None, "status": "Active"})

	def setUp(self):
		permissions.clear_context_cache()
		frappe.db.savepoint("bbhd_app")

	def tearDown(self):
		frappe.db.rollback(save_point="bbhd_app")
		permissions.clear_context_cache()

	def test_staff_report_goes_to_developer_and_md_only(self):
		doc = report(STAFF, visibility=Visibility.MANAGEMENT, priority=Priority.URGENT)
		self.assertEqual(doc.visibility, Visibility.DEVELOPER)  # client visibility is ignored
		self.assertEqual(doc.issue_type, "Complaint")
		self.assertEqual(doc.priority, Priority.URGENT)
		self.assertTrue(doc.due_by)
		for user, can in ((STAFF, True), (DEV, True), (MD, True), (OTHER, False), (MGR, False), (SENIOR, False)):
			self.assertEqual(permissions.can_read_issue(doc, user), can, user)
			listed = as_user(user, frappe.get_list, ISSUE, filters={"name": doc.name}, pluck="name")
			self.assertEqual(bool(listed), can, user)
		self.assertEqual(set(notify.management_users(doc)) & OURS, {DEV, MD})

	def test_feature_request_follows_idea_path(self):
		doc = report(STAFF, app="Help Desk", request_type=RequestType.FEATURE, priority=Priority.URGENT)
		self.assertEqual(doc.priority, Priority.IDEA)
		self.assertEqual(doc.issue_type, "Suggestion")
		self.assertEqual(doc.review_status, ReviewStatus.PENDING)
		self.assertFalse(doc.due_by)
		actions = as_user(DEV, workflow.available_actions, doc)
		self.assertIn("review", actions)
		as_user(DEV, workflow.review_idea, doc.name, ReviewStatus.PLANNED, "Next release", 1)
		self.assertEqual(frappe.db.get_value(ISSUE, doc.name, "review_status"), ReviewStatus.PLANNED)

	def test_app_and_type_are_required_and_validated(self):
		with self.assertRaises(frappe.ValidationError):
			report(STAFF, app="Not an app")
		with self.assertRaises(frappe.ValidationError):
			report(STAFF, request_type="Bug")
		with self.assertRaises(frappe.ValidationError):
			report(STAFF, request_type=None)

	def test_plain_staff_still_cannot_share_with_developer(self):
		with self.assertRaises(frappe.PermissionError):
			as_user(
				STAFF,
				issues.create_issue,
				{"subject": "x", "description": "y", "issue_type": "Complaint", "priority": Priority.NORMAL, "visibility": Visibility.DEVELOPER},
			)

	def test_list_filters_and_summary(self):
		bug = report(STAFF)
		feature = report(STAFF, app="Attendance Manager", request_type=RequestType.FEATURE)
		plain = as_user(
			STAFF,
			issues.create_issue,
			{"subject": "Fan broken", "description": "Room 2", "issue_type": "Complaint", "priority": Priority.NORMAL},
		)
		names = lambda **kw: {r.name for r in as_user(STAFF, issues.list_issues, "mine", **kw)["rows"]}  # noqa: E731
		self.assertEqual(names(kind="app") & {bug.name, feature.name, plain.name}, {bug.name, feature.name})
		self.assertIn(plain.name, names(kind="general"))
		self.assertNotIn(bug.name, names(kind="general"))
		self.assertEqual(names(kind="app", app_name="Attendance Manager"), {feature.name})
		self.assertEqual(names(kind="app", request_type=RequestType.ISSUE), {bug.name})

		mine = as_user(STAFF, issues.app_summary, STAFF)
		self.assertFalse(mine["handles"])
		self.assertEqual((mine["counts"]["issues"], mine["counts"]["features"]), (1, 1))
		dev = as_user(DEV, issues.app_summary, DEV)
		self.assertTrue(dev["handles"])
		self.assertGreaterEqual(dev["counts"]["issues"], 1)

	def test_content_fields_cannot_be_changed_by_form_save(self):
		doc = report(STAFF)
		doc = as_user(MD, frappe.get_doc, ISSUE, doc.name)  # the MD has write access on the desk form
		doc.app_name = "Help Desk"
		with self.assertRaises(frappe.PermissionError):
			as_user(MD, doc.save)
