"""Phone notifications: which events notify whom, and what is sent to OneSignal."""

from unittest.mock import MagicMock, patch

import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.utils.password import set_encrypted_password

from bbhelp_desk import permissions
from bbhelp_desk.constants import ISSUE, ROLE_MANAGER, ROLE_MD, ROLE_SENIOR_MANAGER, ROLE_STAFF, Visibility
from bbhelp_desk.services import issues, push, workflow
from bbhelp_desk.services import suggestions as sug
from bbhelp_desk.tests.test_permissions import as_user, make_user
from bbhelp_desk.tests.test_workflow import create

DOMAIN = "bbhd.test"
STAFF, STAFF2 = f"push.staff@{DOMAIN}", f"push.staff2@{DOMAIN}"
MGR, SENIOR, MD = f"push.mgr@{DOMAIN}", f"push.senior@{DOMAIN}", f"push.md@{DOMAIN}"
SETTINGS = "Helpdesk Settings"


def notes(user, doctype=ISSUE):
	return frappe.get_all(
		"Notification Log", filters={"for_user": user, "document_type": doctype}, pluck="subject", order_by="creation asc"
	)


class TestPush(FrappeTestCase):
	@classmethod
	def setUpClass(cls):
		cls.addClassCleanup(cls._clear)
		super().setUpClass()
		make_user(STAFF, ROLE_STAFF)
		make_user(STAFF2, ROLE_STAFF)
		make_user(MGR, ROLE_STAFF, ROLE_MANAGER)
		make_user(SENIOR, ROLE_STAFF, ROLE_SENIOR_MANAGER)
		make_user(MD, ROLE_STAFF, ROLE_MD)
		frappe.db.set_single_value(SETTINGS, "managers_see_all", 1)

	@classmethod
	def _clear(cls):
		frappe.clear_document_cache(SETTINGS, SETTINGS)
		permissions.clear_context_cache()

	def setUp(self):
		permissions.clear_context_cache()
		frappe.db.savepoint("bbhd_push")
		frappe.db.set_single_value(SETTINGS, {"enable_push": 1, "onesignal_app_id": "app-123"})
		set_encrypted_password(SETTINGS, SETTINGS, "secret-key", "onesignal_api_key")
		frappe.clear_document_cache(SETTINGS, SETTINGS)
		self.enqueue = patch("frappe.enqueue").start()
		self.addCleanup(patch.stopall)

	def tearDown(self):
		frappe.db.rollback(save_point="bbhd_push")
		frappe.clear_document_cache(SETTINGS, SETTINGS)
		frappe.set_user("Administrator")
		permissions.clear_context_cache()

	def push_calls(self):
		return [c for c in self.enqueue.call_args_list if c.args and c.args[0] == "bbhelp_desk.services.push.deliver"]

	def pushed_to(self) -> list[set]:
		return [set(c.kwargs["users"]) for c in self.push_calls()]

	# ---------------------------------------------------------------- issues
	def test_new_issue_goes_to_management_who_can_see_it(self):
		create(STAFF)
		self.assertTrue(notes(MGR) and notes(SENIOR) and notes(MD))
		self.assertFalse(notes(STAFF2))
		self.assertTrue({MGR, SENIOR, MD} <= self.pushed_to()[0])
		self.assertNotIn(STAFF, self.pushed_to()[0])

		self.enqueue.reset_mock()
		create(STAFF, visibility=Visibility.MD_ONLY)
		recipients = self.pushed_to()[0]
		self.assertIn(MD, recipients)
		self.assertFalse(recipients & {MGR, SENIOR})

	def test_status_changes_reach_the_reporter(self):
		name = create(STAFF)
		as_user(MGR, workflow.accept, name)
		self.assertIn(f"is working on {name}", notes(STAFF)[-1])
		as_user(MGR, workflow.close, name)
		self.assertIn("was closed", notes(STAFF)[-1])
		as_user(STAFF, workflow.reopen, name, "Still broken")
		self.assertIn("reopened", notes(MGR)[-1])

	def test_assignment_notifies_assignee_and_reporter(self):
		name = create(STAFF)
		as_user(MD, workflow.assign, name, SENIOR)
		self.assertIn("assigned", notes(SENIOR)[-1])
		self.assertIn("now handling", notes(STAFF)[-1])

	def test_messages_go_to_the_other_side(self):
		name = create(STAFF)
		as_user(MGR, workflow.accept, name)
		self.enqueue.reset_mock()
		as_user(STAFF, issues.add_comment, name, "Any update?")
		self.assertEqual(self.pushed_to(), [{MGR}])
		as_user(MGR, issues.add_comment, name, "Tomorrow")
		self.assertEqual(self.pushed_to()[-1], {STAFF})
		# internal remarks never notify the reporter
		self.enqueue.reset_mock()
		as_user(MGR, issues.add_comment, name, "check budget", None, True)
		self.assertEqual(self.pushed_to(), [])

	def test_push_job_payload(self):
		name = create(STAFF)
		as_user(MGR, workflow.close, name)
		kw = self.push_calls()[-1].kwargs
		self.assertEqual(kw["users"], [STAFF])
		self.assertTrue(kw["enqueue_after_commit"])
		self.assertTrue(kw["url"].endswith(f"/bbhelp/issues/{name}"))
		self.assertEqual(kw["topic"], f"{ISSUE}:{name}")

		response = MagicMock(status_code=200)
		response.json.return_value = {"id": "n1"}
		with patch("requests.post", return_value=response) as post:
			push.deliver(kw["users"], kw["body"], kw["url"], kw["topic"], kw["key"])
		body = post.call_args.kwargs["json"]
		self.assertEqual(post.call_args.kwargs["headers"]["Authorization"], "Key secret-key")
		self.assertEqual(body["app_id"], "app-123")
		self.assertEqual(body["include_aliases"], {"external_id": [STAFF]})
		self.assertIn("closed", body["contents"]["en"])
		self.assertTrue(body["idempotency_key"])

	def test_disabled_push_sends_nothing_but_keeps_inbox(self):
		frappe.db.set_single_value(SETTINGS, "enable_push", 0)
		frappe.clear_document_cache(SETTINGS, SETTINGS)
		create(STAFF)
		self.assertTrue(notes(MGR))
		self.assertEqual(self.push_calls(), [])
		self.assertIsNone(push.public_config())

	def test_unsubscribed_recipients_are_not_logged_as_errors(self):
		self.assertTrue(push._only_unsubscribed({"errors": ["All included players are not subscribed"]}))
		self.assertTrue(push._only_unsubscribed({"errors": {"invalid_aliases": {"external_id": ["x"]}}}))
		self.assertFalse(push._only_unsubscribed({"errors": ["Invalid app_id"]}))

	# ---------------------------------------------------------------- ideas
	def suggest(self, **kw):
		values = {"title": "Water dispenser", "description": "Floor 2 needs one.", "category": "Infrastructure", **kw}
		return as_user(STAFF, sug.create, values)["name"]

	def test_new_idea_goes_to_management(self):
		self.suggest()
		self.assertTrue({MGR, SENIOR, MD} <= self.pushed_to()[0])

	def test_idea_status_and_comments(self):
		name = self.suggest()
		as_user(SENIOR, sug.update_status, name, "Under Review")
		self.assertIn("Under Review", notes(STAFF, "Staff Suggestion")[-1])

		# the author answers: only management that took part hears about it
		self.enqueue.reset_mock()
		as_user(STAFF, sug.comment, name, "Thanks!")
		self.assertEqual(self.pushed_to(), [{SENIOR}])

		# another staff member comments: the author hears about it
		self.enqueue.reset_mock()
		as_user(STAFF2, sug.comment, name, "+1 from me")
		self.assertEqual(self.pushed_to(), [{STAFF}])

	def test_anonymous_idea_comment_does_not_reveal_author(self):
		# new ideas can't be anonymous any more, but older ones keep it
		name = self.suggest()
		frappe.db.set_value("Staff Suggestion", name, "visibility", sug.ANONYMOUS)
		frappe.db.delete("Notification Log", {"document_name": name})
		as_user(STAFF, sug.comment, name, "More detail")
		for subject in frappe.get_all("Notification Log", filters={"document_name": name}, pluck="subject"):
			self.assertNotIn(frappe.db.get_value("User", STAFF, "full_name"), subject)
