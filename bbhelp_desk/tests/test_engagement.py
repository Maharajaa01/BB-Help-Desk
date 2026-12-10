"""Suggestions, announcements and satisfaction: rules, privacy and calculations."""

import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.utils import add_to_date, now_datetime

from bbhelp_desk import permissions
from bbhelp_desk.api import announcements as ann_api
from bbhelp_desk.constants import ISSUE, ROLE_MANAGER, ROLE_MD, ROLE_SENIOR_MANAGER, ROLE_STAFF, Visibility
from bbhelp_desk.services import announcements as ann
from bbhelp_desk.services import issues, satisfaction, workflow
from bbhelp_desk.services import suggestions as sug
from bbhelp_desk.tests.test_permissions import as_user, make_user

DOMAIN = "bbhd.test"
S1, S2, S3 = (f"en.staff{i}@{DOMAIN}" for i in (1, 2, 3))
MGR, SENIOR, MD = f"en.mgr@{DOMAIN}", f"en.senior@{DOMAIN}", f"en.md@{DOMAIN}"


def notes(user, doctype=None):
	f = {"for_user": user}
	if doctype:
		f["document_type"] = doctype
	return frappe.get_all("Notification Log", filters=f, pluck="subject")


class TestEngagement(FrappeTestCase):
	@classmethod
	def setUpClass(cls):
		cls.addClassCleanup(cls._clear)
		super().setUpClass()
		for u in (S1, S2, S3):
			make_user(u, ROLE_STAFF)
		make_user(MGR, ROLE_STAFF, ROLE_MANAGER)
		make_user(SENIOR, ROLE_STAFF, ROLE_SENIOR_MANAGER)
		make_user(MD, ROLE_STAFF, ROLE_MD)
		frappe.db.set_single_value("Helpdesk Settings", "managers_see_all", 1)
		frappe.db.set_single_value("Helpdesk Settings", "allow_self_vote", 0)

	@classmethod
	def _clear(cls):
		frappe.clear_document_cache("Helpdesk Settings", "Helpdesk Settings")
		permissions.clear_context_cache()

	def setUp(self):
		permissions.clear_context_cache()
		frappe.db.savepoint("bbhd_en")

	def tearDown(self):
		frappe.db.rollback(save_point="bbhd_en")
		frappe.set_user("Administrator")
		permissions.clear_context_cache()

	def suggest(self, user=S1, **kw):
		values = {"title": "Water dispenser on floor 2", "description": "Students walk downstairs.", "category": "Infrastructure"}
		values.update(kw)
		return as_user(user, sug.create, values)["name"]

	# ================================================================ suggestions
	def test_staff_have_no_doctype_access(self):
		for dt in ("Staff Suggestion", "Suggestion Vote", "Staff Announcement", "Announcement Acknowledgement"):
			self.assertFalse(frappe.has_permission(dt, "read", user=S1), dt)
		self.assertTrue(frappe.has_permission("Staff Suggestion", "read", user=MGR))

	def test_create_no_longer_needs_category_or_offers_anonymous(self):
		name = self.suggest(category=None)
		self.assertEqual(frappe.db.get_value("Staff Suggestion", name, "category"), "Other")
		with self.assertRaises(frappe.ValidationError):
			self.suggest(visibility="Anonymous to Other Staff")

	def test_anonymous_identity_hidden_from_staff_only(self):
		# new ideas can't be anonymous any more, but older ones keep hiding their author
		name = self.suggest()
		frappe.db.set_value("Staff Suggestion", name, "visibility", "Anonymous to Other Staff")
		as_user(S1, sug.comment, name, "More details from me")
		row = as_user(S2, sug.list_suggestions)["rows"][0]
		self.assertEqual(row["author"], {"name": "Anonymous", "anonymous": True})
		detail = as_user(S2, sug.get, name)
		blob = frappe.as_json(detail)
		self.assertNotIn(S1, blob)
		self.assertNotIn("En.Staff1", blob)  # make_user first name
		self.assertEqual(detail["comments"][0]["commented_by_name"], "Anonymous (author)")
		self.assertTrue(all(h["changed_by_name"] == "Anonymous" for h in detail["history"] if h["event"] == "Created"))
		# the author and management still see who wrote it
		self.assertFalse(as_user(S1, sug.get, name)["author"]["anonymous"])
		self.assertIn("En.Staff1", as_user(MGR, sug.get, name)["author"]["name"])

	def test_management_only_and_hidden(self):
		mo = self.suggest(visibility="Management Only")
		self.assertNotIn(mo, [r["name"] for r in as_user(S2, sug.list_suggestions)["rows"]])
		with self.assertRaises(frappe.DoesNotExistError):
			as_user(S2, sug.get, mo)
		with self.assertRaises(frappe.DoesNotExistError):
			as_user(S2, sug.vote, mo)
		self.assertIn(mo, [r["name"] for r in as_user(S1, sug.list_suggestions)["rows"]])  # author
		self.assertIn(mo, [r["name"] for r in as_user(MGR, sug.list_suggestions)["rows"]])

		pub = self.suggest()
		as_user(MGR, sug.set_hidden, pub, 1, "Duplicate")
		self.assertNotIn(pub, [r["name"] for r in as_user(S2, sug.list_suggestions)["rows"]])

	def test_votes_unique_and_rules(self):
		name = self.suggest()
		as_user(S2, sug.vote, name)
		as_user(S2, sug.vote, name)  # repeat request: still one vote
		self.assertEqual(frappe.db.count("Suggestion Vote", {"suggestion": name}), 1)
		self.assertEqual(frappe.db.get_value("Staff Suggestion", name, "vote_count"), 1)
		dup = frappe.get_doc({"doctype": "Suggestion Vote", "suggestion": name, "user": S2})
		with self.assertRaises((frappe.UniqueValidationError, frappe.DuplicateEntryError)):
			dup.insert(ignore_permissions=True)  # the database refuses it too

		as_user(S3, sug.vote, name)
		self.assertEqual(as_user(S3, sug.unvote, name)["vote_count"], 1)
		with self.assertRaises(frappe.ValidationError):
			as_user(S1, sug.vote, name)  # own suggestion
		frappe.db.set_single_value("Helpdesk Settings", "allow_self_vote", 1)
		self.assertEqual(as_user(S1, sug.vote, name)["vote_count"], 2)
		frappe.db.set_single_value("Helpdesk Settings", "allow_self_vote", 0)

		as_user(MGR, sug.update_status, name, "Rejected", "Not feasible this year")
		with self.assertRaises(frappe.ValidationError):
			as_user(S3, sug.vote, name)  # rejected: voting closed

	def test_status_changes_and_notifications(self):
		name = self.suggest()
		with self.assertRaises(frappe.PermissionError):
			as_user(S2, sug.update_status, name, "Approved")
		with self.assertRaises(frappe.ValidationError):
			as_user(MGR, sug.update_status, name, "Rejected")  # needs a reason
		as_user(S2, sug.vote, name)
		self.assertEqual(notes(S1, "Staff Suggestion"), [])  # votes never notify
		as_user(MGR, sug.update_status, name, "Under Review")
		self.assertEqual(len(notes(S1, "Staff Suggestion")), 1)  # every status change notifies the author
		as_user(MGR, sug.update_status, name, "Approved", "Good idea")
		as_user(SENIOR, sug.update_status, name, "Implemented")
		self.assertEqual(len(notes(S1, "Staff Suggestion")), 3)
		detail = as_user(S1, sug.get, name)
		self.assertTrue(detail["implemented"])
		self.assertEqual(detail["response"]["content"], "Good idea")
		self.assertEqual([h["to_status"] for h in detail["history"]][-1], "Implemented")

	def test_suggestion_chat_close_and_reopen(self):
		from bbhelp_desk.api import files as files_api
		from bbhelp_desk.tests.test_issue_api import jpeg, stage

		name = self.suggest()
		photo = stage(S2, jpeg(), "Photo")
		as_user(S2, sug.comment, name, None, [{"file": photo["file"]}])  # a photo alone is a message
		with self.assertRaises(frappe.ValidationError):
			as_user(S2, sug.comment, name, "  ")
		c = as_user(S3, sug.get, name)["comments"][0]
		self.assertFalse(c["mine"])
		self.assertTrue(as_user(S2, sug.get, name)["comments"][0]["mine"])
		url = c["attachments"][0]["file_url"]
		self.assertIn("Suggestion+Comment", url)
		from urllib.parse import parse_qsl

		args = dict(parse_qsl(url.split("?", 1)[1]))
		as_user(S3, files_api.get, **args)
		self.assertEqual(frappe.local.response["type"], "download")
		as_user(MGR, sug.set_hidden, name, 1)
		with self.assertRaises(frappe.DoesNotExistError):
			as_user(S3, files_api.get, **args)
		as_user(MGR, sug.set_hidden, name, 0)

		as_user(MGR, sug.update_status, name, "Closed")
		self.assertFalse(as_user(S2, sug.get, name)["can_comment"])
		with self.assertRaises(frappe.ValidationError):
			as_user(S2, sug.comment, name, "wait")
		self.assertTrue(as_user(S1, sug.get, name)["can_reopen"])
		self.assertFalse(as_user(S2, sug.get, name)["can_reopen"])
		with self.assertRaises(frappe.PermissionError):
			as_user(S2, sug.reopen, name, "please")
		with self.assertRaises(frappe.ValidationError):
			as_user(S1, sug.reopen, name, " ")
		as_user(S1, sug.reopen, name, "Students still struggle")
		self.assertEqual(frappe.db.get_value("Staff Suggestion", name, "status"), "Under Review")
		self.assertTrue(any("reopened" in s for s in notes(MGR, "Staff Suggestion")))
		with self.assertRaises(frappe.ValidationError):
			as_user(S1, sug.reopen, name, "again")

	def test_dashboard(self):
		a = self.suggest(category="Technology")
		self.suggest(category="Technology")
		as_user(MGR, sug.update_status, a, "Implemented")
		with self.assertRaises(frappe.PermissionError):
			as_user(S1, sug.dashboard)
		d = as_user(MGR, sug.dashboard, category="Technology")
		self.assertEqual(d["total"], 2)
		self.assertEqual(d["implementation_rate"], 50.0)
		self.assertEqual(d["monthly"][-1]["n"], 2)

	# ================================================================ announcements
	def announce(self, **kw):
		values = {"title": "Staff meeting Friday", "description": "In the hall at 4pm.", "category": "Meeting"}
		values.update(kw)
		return as_user(SENIOR, ann.save, values)["name"]

	def test_only_management_writes(self):
		with self.assertRaises(frappe.PermissionError):
			as_user(S1, ann.save, {"title": "x", "description": "y"})
		name = self.announce()
		with self.assertRaises(frappe.PermissionError):
			as_user(S1, ann.publish, name)
		with self.assertRaises(frappe.DoesNotExistError):
			as_user(S1, ann.get, name)  # drafts are invisible to staff

	def test_announcement_audio(self):
		from bbhelp_desk.tests.test_issue_api import stage, webm

		clip = stage(SENIOR, webm(), "Voice")["file"]
		name = as_user(
			SENIOR,
			ann.save,
			{"title": "Message from the MD", "description": "Please listen."},
			attachments=[{"file": clip, "duration": 240}],  # longer than an issue voice note
		)["name"]
		rows = frappe.get_all("Helpdesk Attachment", filters={"parent": name}, fields=["attachment_type", "duration"])
		self.assertEqual([(r.attachment_type, r.duration) for r in rows], [("Voice", 240)])
		as_user(SENIOR, ann.publish, name)
		d = as_user(S1, ann.get, name)
		self.assertEqual([x["attachment_type"] for x in d["attachments"]], ["Voice"])
		self.assertIn("bbhelp_desk.api.files.get", d["attachments"][0]["file_url"])

		# only one clip per announcement, and at most 5 minutes
		second = stage(SENIOR, webm(), "Voice")["file"]
		with self.assertRaises(frappe.ValidationError):
			as_user(SENIOR, ann.save, {"title": "x", "description": "y"}, name, [{"file": second, "duration": 10}])
		with self.assertRaises(frappe.ValidationError):
			as_user(SENIOR, ann.save, {"title": "x", "description": "y"}, None, [{"file": second, "duration": 400}])

	def test_publish_view_acknowledge(self):
		name = self.announce(require_acknowledgement=1, priority="Critical")
		res = as_user(SENIOR, ann.publish, name)
		users = set(frappe.get_all("Announcement Acknowledgement", filters={"announcement": name}, pluck="user"))
		self.assertTrue({S1, S2, MGR, MD} <= users)
		self.assertNotIn(SENIOR, users)  # not the publisher
		self.assertEqual(res["target_count"], len(users))
		self.assertEqual(len(notes(S1, "Staff Announcement")), 1)
		ann._notify_audience(frappe.get_doc("Staff Announcement", name))
		self.assertEqual(len(notes(S1, "Staff Announcement")), 1)  # no duplicates

		self.assertEqual([p.name for p in as_user(S1, ann.pending_critical)], [name])
		self.assertIn(name, [r["name"] for r in as_user(S1, ann.feed, "important")["rows"]])
		d = as_user(S1, ann.get, name)
		self.assertTrue(d["viewed"] and d["can_acknowledge"] and not d["acknowledged"])
		as_user(S1, ann.acknowledge, name)
		self.assertEqual(as_user(S1, ann.pending_critical), [])
		st = ann.stats(name)
		self.assertEqual((st["viewed"], st["acknowledged"]), (1, 1))
		# S2 has not acknowledged; nobody can do it for them
		row = frappe.db.get_value("Announcement Acknowledgement", {"announcement": name, "user": S2}, "acknowledged_at")
		self.assertIsNone(row)
		r = as_user(MD, ann.report, announcement=name, ack_status="not_acknowledged")
		self.assertNotIn(S1, [x.get("employee_name") for x in r["rows"]])
		self.assertEqual(r["summary"]["acknowledged"], 1)
		# each count filters the report to exactly those people
		for status, key in (("viewed", "viewed"), ("acknowledged", "acknowledged"), ("not_viewed", "not_viewed"), ("not_acknowledged", "not_acknowledged")):
			r = as_user(MD, ann.report, announcement=name, ack_status=status)
			self.assertEqual(r["total"], r["summary"][key], status)

		# an announcement without acknowledgement never shows up as "not acknowledged"
		plain = self.announce(title="FYI only")
		as_user(SENIOR, ann.publish, plain)
		self.assertEqual(ann.stats(plain)["not_acknowledged"], 0)
		rows = as_user(MD, ann.report, ack_status="not_acknowledged", page_length=200)["rows"]
		self.assertNotIn(plain, {x["announcement"] for x in rows})

	def test_department_audience_and_outsiders(self):
		dept = frappe.get_all("Department", filters={"is_group": 0}, pluck="name", limit=1)[0]
		emp = frappe.get_all("Employee", filters={"user_id": ["is", "not set"]}, pluck="name", limit=1)[0]
		frappe.db.set_value("Employee", emp, {"user_id": S1, "department": dept, "status": "Active"})
		name = self.announce(target_audience="Specific Department", department=dept)  # legacy payload still works
		self.assertEqual(frappe.db.get_value("Staff Announcement", name, "target_audience"), "Specific Departments")
		as_user(SENIOR, ann.publish, name)
		self.assertTrue(as_user(S1, ann.get, name)["is_recipient"])
		with self.assertRaises(frappe.DoesNotExistError):
			as_user(S2, ann.get, name)
		with self.assertRaises(frappe.DoesNotExistError):
			as_user(S2, ann.acknowledge, name)

	def test_multiple_departments_audience(self):
		d1, d2 = frappe.get_all("Department", filters={"is_group": 0}, pluck="name", limit=2)
		e1, e2 = frappe.get_all("Employee", filters={"user_id": ["is", "not set"]}, pluck="name", limit=2)
		frappe.db.set_value("Employee", e1, {"user_id": S1, "department": d1, "status": "Active"})
		frappe.db.set_value("Employee", e2, {"user_id": S2, "department": d2, "status": "Active"})
		name = self.announce(target_audience="Specific Departments", selected_departments=[d1, d2, d1])
		self.assertEqual(as_user(MD, ann.get, name)["selected_departments"], [d1, d2])
		as_user(SENIOR, ann.publish, name)
		self.assertTrue(as_user(S1, ann.get, name)["is_recipient"])
		self.assertTrue(as_user(S2, ann.get, name)["is_recipient"])
		with self.assertRaises(frappe.ValidationError):
			self.announce(target_audience="Specific Departments", selected_departments=["No Such Dept"])

	def test_selected_employees_must_be_active(self):
		e1, e2 = frappe.get_all("Employee", filters={"user_id": ["is", "not set"]}, pluck="name", limit=2)
		frappe.db.set_value("Employee", e1, {"user_id": S1, "status": "Active"})
		frappe.db.set_value("Employee", e2, {"user_id": S2, "status": "Left", "relieving_date": "2026-01-01"})
		picker = {e["name"] for e in as_user(MD, ann_api.employees)}
		self.assertIn(e1, picker)
		self.assertNotIn(e2, picker)
		name = self.announce(target_audience="Selected Employees", selected_employees=[e1, e2])
		self.assertEqual([e["employee"] for e in as_user(MD, ann.get, name)["selected_employees"]], [e1])
		# an employee who leaves after the draft is saved is not notified on publish
		frappe.db.set_value("Employee", e1, {"status": "Left", "relieving_date": "2026-01-01"})
		with self.assertRaises(frappe.ValidationError):
			as_user(SENIOR, ann.publish, name)

	def test_scheduled_publish_and_expiry(self):
		name = self.announce(publish_date=add_to_date(now_datetime(), hours=2))
		as_user(SENIOR, ann.publish, name)
		with self.assertRaises(frappe.DoesNotExistError):
			as_user(S1, ann.get, name)  # not yet live
		self.assertEqual(notes(S1, "Staff Announcement"), [])
		frappe.db.set_value("Staff Announcement", name, {"publish_date": add_to_date(now_datetime(), minutes=-1), "expiry_date": add_to_date(now_datetime(), seconds=1)})
		ann.run_schedule()
		self.assertEqual(len(notes(S1, "Staff Announcement")), 1)
		frappe.db.set_value("Staff Announcement", name, "expiry_date", add_to_date(now_datetime(), minutes=-1))
		ann.run_schedule()
		self.assertEqual(frappe.db.get_value("Staff Announcement", name, "status"), "Expired")
		self.assertIn(name, [r["name"] for r in as_user(S1, ann.feed, "archived")["rows"]])

	# ================================================================ satisfaction
	def issue(self, user=S1, **kw):
		values = {"subject": "Fan broken", "description": "Room 4", "issue_type": "Complaint", "priority": "Normal", "visibility": Visibility.MANAGEMENT}
		values.update(kw)
		return as_user(user, issues.create_issue, values).name

	def test_feedback_cycles_and_notifications(self):
		name = self.issue()
		as_user(MGR, workflow.accept, name)
		as_user(MGR, workflow.submit_solution, name, "Fixed")
		self.assertEqual(len(notes(S1, ISSUE)), 2)  # reporter told about the pick-up and the solution
		mgr_before = len(notes(MGR, ISSUE))  # includes "new issue"
		as_user(S1, workflow.reopen, name, "Still noisy", 2, "Partially")
		self.assertEqual(len(notes(MGR, ISSUE)), mgr_before + 1)  # assigned manager told about the reopen
		fb = frappe.get_all("Helpdesk Feedback", filters={"issue": name}, fields=["cycle", "score", "verdict", "problem_solved", "manager"])
		self.assertEqual((fb[0].cycle, fb[0].score, fb[0].verdict, fb[0].problem_solved, fb[0].manager), (1, 2, "Solution Not OK", "Partially", MGR))

		as_user(MGR, workflow.submit_solution, name, "Replaced the fan")
		as_user(S1, workflow.confirm, name, 5, "Great", "Yes")
		self.assertEqual(sorted(frappe.get_all("Helpdesk Feedback", filters={"issue": name}, pluck="cycle")), [1, 2])
		self.assertEqual(len(as_user(S1, issues.get_issue, name)["feedback"]), 2)  # history kept
		with self.assertRaises(frappe.ValidationError):
			as_user(S1, workflow.confirm, name, 5)  # nothing waiting any more

	def test_dashboard_with_no_feedback(self):
		frappe.db.delete("Helpdesk Feedback")  # inside the test savepoint
		d = as_user(SENIOR, satisfaction.dashboard)
		self.assertEqual((d["responses"], d["rated"], d["average"], d["satisfaction_percent"]), (0, 0, None, None))
		self.assertEqual(len(d["monthly"]), 12)
		self.assertIsInstance(as_user(SENIOR, satisfaction.manager_performance), list)

	def test_low_rating_does_not_decide(self):
		name = self.issue()
		as_user(MGR, workflow.submit_solution, name, "Done")
		as_user(S1, workflow.confirm, name, 1, None, "Yes")  # unhappy but accepts
		self.assertEqual(frappe.db.get_value(ISSUE, name, "status"), "Resolved")

	def test_dashboard_math_and_md_only(self):
		frappe.db.delete("Helpdesk Feedback")  # real responses on the site; inside the test savepoint
		ratings = [5, 4, 2, None]
		for r in ratings:
			n = self.issue()
			as_user(MGR, workflow.submit_solution, n, "Done")
			as_user(S1, workflow.confirm, n, r)
		secret = self.issue(visibility=Visibility.MD_ONLY)
		as_user(MD, workflow.submit_solution, secret, "Handled")
		as_user(S1, workflow.confirm, secret, 1)

		d = as_user(SENIOR, satisfaction.dashboard)
		self.assertEqual((d["responses"], d["rated"]), (4, 3))  # MD Only excluded, missing rating not counted
		self.assertEqual(d["average"], round(11 / 3, 2))
		self.assertEqual(d["satisfaction_percent"], round(2 * 100 / 3, 1))
		md = as_user(MD, satisfaction.dashboard)
		self.assertEqual(md["responses"], 5)
		with self.assertRaises(frappe.PermissionError):
			as_user(S1, satisfaction.dashboard)
		perf = as_user(SENIOR, satisfaction.manager_performance)
		mgr = next(p for p in perf if p["user"] == MGR)
		self.assertEqual((mgr["handled"], mgr["positive"], mgr["responses"]), (4, 2, 4))
		self.assertEqual(len(as_user(S1, satisfaction.my_feedback)["rows"]), 5)
