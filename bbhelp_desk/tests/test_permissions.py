"""Record-level permission tests for every role.

Everything is created inside the test transaction and rolled back afterwards.
Run:  bench --site <test-site> run-tests --app bbhelp_desk
"""

import frappe
from frappe.tests.utils import FrappeTestCase

from bbhelp_desk import permissions
from bbhelp_desk.constants import (
	ISSUE,
	ROLE_MANAGER,
	ROLE_MD,
	ROLE_SENIOR_MANAGER,
	ROLE_STAFF,
	Priority,
	ReviewStatus,
	Status,
	Visibility,
)

DOMAIN = "bbhd.test"
STAFF1, STAFF2 = f"staff1@{DOMAIN}", f"staff2@{DOMAIN}"
MGR1, MGR2 = f"manager1@{DOMAIN}", f"manager2@{DOMAIN}"
SENIOR, MD = f"senior@{DOMAIN}", f"md@{DOMAIN}"


def make_user(email, *roles):
	user = frappe.get_doc(
		{
			"doctype": "User",
			"email": email,
			"first_name": email.split("@")[0].title(),
			"send_welcome_email": 0,
			"user_type": "System User",
		}
	)
	user.flags.no_welcome_mail = True
	user.insert(ignore_permissions=True)
	user.add_roles(*roles)


def as_user(user, fn, *args, **kwargs):
	previous = frappe.session.user
	frappe.set_user(user)
	try:
		return fn(*args, **kwargs)
	finally:
		frappe.set_user(previous)


def new_issue(user, **values):
	doc = {
		"doctype": ISSUE,
		"subject": values.pop("subject", "Projector not working"),
		"description": values.pop("description", "Room 3 projector shows no signal."),
		"issue_type": "Complaint",
		"priority": Priority.NORMAL,
		"visibility": Visibility.MANAGEMENT,
	}
	doc.update(values)
	return as_user(user, lambda: frappe.get_doc(doc).insert())


def service_save(doc, **values):
	doc.reload()
	doc.update(values)
	doc.flags.via_service = True
	doc.save(ignore_permissions=True)
	return doc


class TestHelpdeskPermissions(FrappeTestCase):
	@classmethod
	def setUpClass(cls):
		# Registered before FrappeTestCase's rollback cleanup, so it runs after the rollback.
		cls.addClassCleanup(cls._clear_caches)
		super().setUpClass()

		for email, roles in (
			(STAFF1, [ROLE_STAFF]),
			(STAFF2, [ROLE_STAFF]),
			(MGR1, [ROLE_STAFF, ROLE_MANAGER]),
			(MGR2, [ROLE_STAFF, ROLE_MANAGER]),
			(SENIOR, [ROLE_STAFF, ROLE_SENIOR_MANAGER]),
			(MD, [ROLE_STAFF, ROLE_MD]),
		):
			make_user(email, *roles)

		cls.dept1, cls.dept2 = frappe.get_all("Department", filters={"is_group": 0}, pluck="name", limit=2)

		settings = frappe.get_doc("Helpdesk Settings")
		settings.managers_see_all = 0  # these tests cover the scoped-manager rules
		settings.append("manager_scopes", {"manager": MGR2, "department": cls.dept1})
		settings.save(ignore_permissions=True)
		permissions.clear_context_cache()

		# A: staff1, shared, dept1      -> visible to manager2 through department scope
		# B: staff1, MD only            -> only staff1 and MD
		# C: staff2, shared, dept2, assigned to manager1
		cls.a = new_issue(STAFF1, department=cls.dept1)
		cls.b = new_issue(
			STAFF1,
			subject="Confidential complaint",
			visibility=Visibility.MD_ONLY,
			attachments=[{"attachment_type": "Photo", "file_url": "/private/files/bbhd-secret.png"}],
		)
		cls.c = new_issue(STAFF2, department=cls.dept2)
		service_save(cls.c, assigned_to=MGR1)
		cls.ours = [cls.a.name, cls.b.name, cls.c.name]

	@classmethod
	def _clear_caches(cls):
		frappe.clear_document_cache("Helpdesk Settings", "Helpdesk Settings")
		permissions.clear_context_cache()

	def setUp(self):
		permissions.clear_context_cache()
		frappe.db.savepoint("bbhd_test")

	def tearDown(self):
		frappe.db.rollback(save_point="bbhd_test")
		frappe.set_user("Administrator")

	def visible(self, user):
		return set(
			as_user(user, frappe.get_list, ISSUE, filters={"name": ["in", self.ours]}, pluck="name")
		)

	# ---------------------------------------------------------------- creation
	def test_reporter_and_workflow_fields_cannot_be_spoofed(self):
		doc = new_issue(
			STAFF2,
			raised_by=MD,
			status=Status.RESOLVED,
			is_overdue=1,
			escalation_level=1,
			assigned_to=MGR1,
		)
		self.assertEqual(doc.raised_by, STAFF2)
		self.assertEqual(doc.status, Status.RECEIVED)
		self.assertFalse(doc.is_overdue)
		self.assertFalse(doc.escalation_level)
		self.assertFalse(doc.assigned_to)
		self.assertTrue(doc.due_by)

	def test_targets_by_priority(self):
		urgent = new_issue(STAFF1, priority=Priority.URGENT)
		self.assertTrue(urgent.ack_due_by and urgent.due_by)
		idea = new_issue(STAFF1, priority=Priority.IDEA, issue_type="Suggestion")
		self.assertFalse(idea.due_by)
		self.assertEqual(idea.review_status, ReviewStatus.PENDING)
		self.assertTrue(idea.review_week)

	# ---------------------------------------------------------------- visibility matrix
	def test_visibility_matrix(self):
		a, b, c = self.a.name, self.b.name, self.c.name
		expected = {
			STAFF1: {a, b},
			STAFF2: {c},
			MGR1: {c},
			MGR2: {a},
			SENIOR: {a, c},
			MD: {a, b, c},
		}
		for user, names in expected.items():
			with self.subTest(user=user):
				self.assertEqual(self.visible(user), names)
				# the has_permission hook must agree with the list condition
				for doc in (self.a, self.b, self.c):
					allowed = frappe.has_permission(ISSUE, "read", doc=doc, user=user)
					self.assertEqual(bool(allowed), doc.name in names, f"{user} / {doc.name}")

	def test_confidential_hidden_from_search_count_and_get_value(self):
		from frappe.client import get_value
		from frappe.desk.search import search_link

		for user in (SENIOR, MGR1, MGR2, STAFF2):
			with self.subTest(user=user):
				results = as_user(
					user, search_link, ISSUE, self.b.name, ignore_user_permissions=1, page_length=50
				)
				self.assertNotIn(self.b.name, [r.get("value") for r in results])
				n =as_user(user, frappe.get_list, ISSUE, filters={"name": self.b.name}, pluck="name")
				self.assertEqual(n, [])
				self.assertFalse(as_user(user, get_value, ISSUE, "subject", {"name": self.b.name}))

	def test_confidential_child_rows_hidden(self):
		for user, can_see in ((SENIOR, False), (MGR2, False), (STAFF2, False), (STAFF1, True), (MD, True)):
			with self.subTest(user=user):
				parents = as_user(
					user,
					frappe.get_list,
					"Helpdesk Attachment",
					parent_doctype=ISSUE,
					filters={"parent": self.b.name},
					fields=["parent"],
					pluck="parent",
				)
				self.assertEqual(bool(parents), can_see)

	def test_confidential_private_file(self):
		file = frappe.get_doc(
			{
				"doctype": "File",
				"file_name": "bbhd-secret.txt",
				"content": b"secret",
				"is_private": 1,
				"attached_to_doctype": ISSUE,
				"attached_to_name": self.b.name,
			}
		).insert(ignore_permissions=True)
		for user, can_read in ((SENIOR, False), (MGR1, False), (STAFF2, False), (STAFF1, True), (MD, True)):
			with self.subTest(user=user):
				self.assertEqual(bool(frappe.has_permission("File", "read", doc=file, user=user)), can_read)

	# ---------------------------------------------------------------- guards
	def test_md_only_issue_cannot_be_assigned_to_non_md(self):
		for user in (SENIOR, MGR1):
			with self.subTest(user=user), self.assertRaises(frappe.PermissionError):
				service_save(frappe.get_doc(ISSUE, self.b.name), assigned_to=user)
		service_save(frappe.get_doc(ISSUE, self.b.name), assigned_to=MD)

	def test_protected_fields_need_service(self):
		doc = frappe.get_doc(ISSUE, self.a.name)
		doc.status = Status.IN_PROGRESS
		with self.assertRaises(frappe.PermissionError):
			as_user(MD, doc.save)

		doc = frappe.get_doc(ISSUE, self.a.name)
		doc.subject = "Edited"
		with self.assertRaises(frappe.PermissionError):
			as_user(MD, doc.save)

	def test_form_resave_with_string_values_is_not_a_change(self):
		"""Desk saves send datetimes as strings; that must not trip the protected-field guard."""
		doc = frappe.get_doc(ISSUE, self.a.name)
		doc.due_by = str(doc.due_by)
		doc.escalation_level = "0"
		doc.visibility = Visibility.MANAGEMENT
		as_user(MD, doc.save)

	def test_only_md_changes_visibility(self):
		doc = frappe.get_doc(ISSUE, self.a.name)
		doc.visibility = Visibility.MD_ONLY
		doc.flags.via_service = True
		with self.assertRaises(frappe.PermissionError):
			as_user(SENIOR, doc.save, ignore_permissions=True)
		doc = frappe.get_doc(ISSUE, self.a.name)
		doc.visibility = Visibility.MD_ONLY
		as_user(MD, doc.save)
		self.assertEqual(self.visible(SENIOR) & {self.a.name}, set())

	def test_status_transitions(self):
		doc = new_issue(STAFF1)
		with self.assertRaises(frappe.ValidationError):
			service_save(doc, status=Status.REOPENED)
		with self.assertRaises(frappe.ValidationError):
			service_save(doc, status=Status.RESOLVED)  # normal issues need a confirmed solution
		service_save(doc, status=Status.IN_PROGRESS)
		service_save(doc, status=Status.SOLUTION_SUBMITTED)
		service_save(doc, status=Status.REOPENED)

		idea = new_issue(STAFF1, priority=Priority.IDEA, issue_type="Suggestion")
		service_save(idea, status=Status.RESOLVED)

	# ---------------------------------------------------------------- comments & logs
	def comment(self, user, issue, content="Update", **kw):
		return as_user(
			user,
			lambda: frappe.get_doc(
				{"doctype": "Helpdesk Comment", "issue": issue, "content": content, **kw}
			).insert(ignore_permissions=True),
		)

	def test_internal_remarks_hidden_from_reporter(self):
		public = self.comment(SENIOR, self.a.name, comment_type="Progress Update")
		internal = self.comment(SENIOR, self.a.name, comment_type="Management Remark")
		self.assertTrue(internal.is_internal)

		def seen(user):
			return set(
				as_user(
					user, frappe.get_list, "Helpdesk Comment", filters={"issue": self.a.name}, pluck="name"
				)
			)

		self.assertIn(public.name, seen(STAFF1))
		self.assertNotIn(internal.name, seen(STAFF1))
		self.assertEqual(seen(MGR2), {public.name, internal.name})
		self.assertEqual(seen(MGR1), set())
		self.assertFalse(frappe.has_permission("Helpdesk Comment", "read", doc=internal, user=STAFF1))
		self.assertTrue(frappe.has_permission("Helpdesk Comment", "read", doc=internal, user=MD))

	def test_comment_authoring_rules(self):
		self.comment(STAFF1, self.a.name, content="Still broken")
		with self.assertRaises(frappe.PermissionError):
			self.comment(STAFF1, self.a.name, comment_type="Solution")
		with self.assertRaises(frappe.PermissionError):
			self.comment(MGR1, self.a.name)  # not in manager1's scope
		with self.assertRaises(frappe.PermissionError):
			self.comment(SENIOR, self.b.name)  # confidential

	def test_status_history_follows_issue(self):
		row = frappe.get_doc(
			{"doctype": "Helpdesk Status History", "issue": self.b.name, "event": "Created", "to_status": "Received"}
		).insert(ignore_permissions=True)
		for user, can_see in ((SENIOR, False), (MGR2, False), (STAFF1, True), (MD, True)):
			with self.subTest(user=user):
				names = as_user(
					user, frappe.get_list, "Helpdesk Status History", filters={"name": row.name}, pluck="name"
				)
				self.assertEqual(bool(names), can_see)

	# ---------------------------------------------------------------- MD tasks
	def test_md_task_access(self):
		task = as_user(
			MD,
			lambda: frappe.get_doc(
				{"doctype": "MD Task", "task_title": "Check lab chairs", "assigned_to": MGR1}
			).insert(),
		)
		self.assertEqual(task.assigned_by, MD)
		personal = as_user(
			MD, lambda: frappe.get_doc({"doctype": "MD Task", "task_title": "Call parents", "assigned_to": MD}).insert()
		)
		self.assertTrue(personal.is_personal)

		def seen(user):
			return set(as_user(user, frappe.get_list, "MD Task", pluck="name"))

		self.assertIn(task.name, seen(MGR1))
		self.assertNotIn(task.name, seen(MGR2))
		self.assertNotIn(personal.name, seen(SENIOR))

		# assignee may update status but not the task itself
		doc = frappe.get_doc("MD Task", task.name)
		doc.status = "Completed"
		as_user(MGR1, doc.save)
		self.assertTrue(doc.completed_at)
		doc.task_title = "Something else"
		with self.assertRaises(frappe.PermissionError):
			as_user(MGR1, doc.save)

		with self.assertRaises(frappe.ValidationError):
			as_user(
				SENIOR,
				lambda: frappe.get_doc({"doctype": "MD Task", "task_title": "x", "assigned_to": STAFF1}).insert(),
			)

	# ---------------------------------------------------------------- shift handover
	def test_handover_rejects_confidential_issues(self):
		employees = frappe.get_all("Employee", filters={"status": "Active"}, pluck="name", limit=2)
		if len(employees) < 2:
			self.skipTest("needs two active employees")

		def handover(issue):
			return as_user(
				MD,
				lambda: frappe.get_doc(
					{
						"doctype": "Shift Handover",
						"from_employee": employees[0],
						"to_employee": employees[1],
						"handover_notes": "Pending items",
						"pending_issues": [{"issue": issue}],
					}
				).insert(),
			)

		with self.assertRaises(frappe.ValidationError):
			handover(self.b.name)
		doc = handover(self.a.name)
		self.assertEqual(doc.pending_issues[0].subject, self.a.subject)
