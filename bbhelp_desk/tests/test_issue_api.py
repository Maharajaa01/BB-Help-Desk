"""Phase 2 service/API tests: uploads, issue creation, listing, detail, comments."""

import os
import secrets
from io import BytesIO

import frappe
from frappe.tests.utils import FrappeTestCase

from bbhelp_desk import permissions
from bbhelp_desk.api import issues as api
from bbhelp_desk.constants import ISSUE, ROLE_MD, ROLE_SENIOR_MANAGER, ROLE_STAFF, Visibility
from bbhelp_desk.services import files
from bbhelp_desk.tests.test_permissions import as_user, make_user

DOMAIN = "bbhd.test"
STAFF1, STAFF2 = f"api.staff1@{DOMAIN}", f"api.staff2@{DOMAIN}"
SENIOR, MD = f"api.senior@{DOMAIN}", f"api.md@{DOMAIN}"


def jpeg():
	"""A real, unique JPEG (random pixels), so Frappe never de-duplicates against a site file."""
	from PIL import Image

	buf = BytesIO()
	Image.frombytes("RGB", (8, 8), secrets.token_bytes(8 * 8 * 3)).save(buf, "JPEG", quality=100)
	return buf.getvalue()


def webm():
	return b"\x1a\x45\xdf\xa3" + secrets.token_bytes(64)


def stage(user, content, kind):
	return as_user(user, files.stage_upload, content, kind)


def create(user, **kw):
	values = {
		"subject": "Fan not working",
		"description": "The fan in room 5 stopped.",
		"issue_type": "Complaint",
		"priority": "Normal",
		"visibility": Visibility.MANAGEMENT,
	}
	values.update(kw)
	return as_user(user, api.create_issue, **values)


class TestIssueApi(FrappeTestCase):
	@classmethod
	def setUpClass(cls):
		cls.addClassCleanup(permissions.clear_context_cache)
		super().setUpClass()
		make_user(STAFF1, ROLE_STAFF)
		make_user(STAFF2, ROLE_STAFF)
		make_user(SENIOR, ROLE_STAFF, ROLE_SENIOR_MANAGER)
		make_user(MD, ROLE_STAFF, ROLE_MD)
		files.ensure_folder()

	def setUp(self):
		permissions.clear_context_cache()
		frappe.db.savepoint("bbhd_api")

	def tearDown(self):
		frappe.db.rollback(save_point="bbhd_api")
		frappe.set_user("Administrator")

	# ---------------------------------------------------------------- uploads
	def test_stage_upload_sniffs_content(self):
		staged = stage(STAFF1, jpeg(), "Photo")
		f = frappe.get_doc("File", staged["file"])
		self.assertTrue(f.is_private)
		self.assertEqual(f.folder, files.FOLDER)
		self.assertTrue(f.file_name.startswith("bbhd-photo-") and f.file_name.endswith(".jpg"))
		self.assertTrue(os.path.exists(f.get_full_path()))

		with self.assertRaises(frappe.ValidationError):
			stage(STAFF1, jpeg(), "Voice")  # photo bytes claimed as voice
		with self.assertRaises(frappe.ValidationError):
			stage(STAFF1, b"<html><script>alert(1)</script>", "Photo")
		with self.assertRaises(frappe.ValidationError):
			stage(STAFF1, b"\x00\x00\x00\x18ftypheic" + secrets.token_bytes(16), "Photo")
		with self.assertRaises(frappe.ValidationError):
			stage(STAFF1, b"\xff\xd8\xff" + b"0" * (files.MAX_BYTES["Photo"]), "Photo")
		with self.assertRaises(frappe.ValidationError):  # JPEG header but not a decodable image
			stage(STAFF1, b"\xff\xd8\xff\xe0" + secrets.token_bytes(64), "Photo")

	def test_create_issue_with_attachments(self):
		photo = stage(STAFF1, jpeg(), "Photo")
		voice = stage(STAFF1, webm(), "Voice")
		res = create(
			STAFF1,
			attachments=[{"file": photo["file"]}, {"file": voice["file"], "duration": 42.37}],
		)
		doc = frappe.get_doc(ISSUE, res["name"])
		self.assertEqual(doc.raised_by, STAFF1)
		self.assertEqual([a.attachment_type for a in doc.attachments], ["Photo", "Voice"])
		self.assertAlmostEqual(doc.attachments[1].duration, 42.4)
		self.assertEqual(
			frappe.db.get_value("File", photo["file"], ["attached_to_doctype", "attached_to_name"]),
			(ISSUE, doc.name),
		)
		history = frappe.get_all("Helpdesk Status History", filters={"issue": doc.name}, pluck="event")
		self.assertEqual(history, ["Created"])

	def test_cannot_claim_someone_elses_or_used_upload(self):
		photo = stage(STAFF1, jpeg(), "Photo")
		with self.assertRaises(frappe.ValidationError):
			create(STAFF2, attachments=[{"file": photo["file"]}])
		create(STAFF1, attachments=[{"file": photo["file"]}])
		with self.assertRaises(frappe.ValidationError):  # already attached
			create(STAFF1, attachments=[{"file": photo["file"]}])

	def test_attachment_limits(self):
		voices = [stage(STAFF1, webm(), "Voice") for _ in range(2)]
		with self.assertRaises(frappe.ValidationError):
			create(STAFF1, attachments=[{"file": v["file"], "duration": 10} for v in voices])
		with self.assertRaises(frappe.ValidationError):
			create(STAFF1, attachments=[{"file": voices[0]["file"], "duration": 300}])

	def test_idea_forces_suggestion_type(self):
		res = create(STAFF1, priority="Idea / Feedback", issue_type="Complaint")
		self.assertEqual(frappe.db.get_value(ISSUE, res["name"], "issue_type"), "Suggestion")

	# ---------------------------------------------------------------- list & detail
	def test_list_views_and_summary(self):
		mine = create(STAFF1)["name"]
		secret = create(STAFF1, visibility=Visibility.MD_ONLY)["name"]
		other = create(STAFF2)["name"]

		names = lambda user, **kw: {r.name for r in as_user(user, api.list_issues, **kw)["rows"]}  # noqa: E731
		self.assertEqual(names(STAFF1, view="mine"), {mine, secret})
		self.assertEqual(names(STAFF1, view="all"), {mine, secret})
		senior_all = names(SENIOR, view="all", page_length=100)
		self.assertTrue({mine, other} <= senior_all)
		self.assertNotIn(secret, senior_all)
		self.assertIn(secret, names(MD, view="all", page_length=100))

		res = as_user(STAFF1, api.list_issues, view="mine", search=mine)
		self.assertEqual([r.name for r in res["rows"]], [mine])
		self.assertEqual(res["total"], 1)

		summary = as_user(STAFF1, api.my_summary)
		self.assertEqual(summary["counts"]["open"], 2)
		self.assertEqual(len(summary["recent"]), 2)

	def test_issue_detail_permissions_and_internal_comments(self):
		name = create(STAFF1)["name"]
		secret = create(STAFF1, visibility=Visibility.MD_ONLY)["name"]

		as_user(STAFF1, api.add_comment, name, "Any update?")
		voice = stage(SENIOR, webm(), "Voice")
		as_user(SENIOR, api.add_comment, name, "Checking with vendor", [{"file": voice["file"], "duration": 5}], 1)

		reporter_view = as_user(STAFF1, api.get_issue, name)
		self.assertEqual([c.content for c in reporter_view["comments"]], ["Any update?"])
		self.assertTrue(reporter_view["viewer"]["is_reporter"])
		self.assertFalse(reporter_view["viewer"]["can_add_internal"])

		senior_view = as_user(SENIOR, api.get_issue, name)
		self.assertEqual(len(senior_view["comments"]), 2)
		internal = senior_view["comments"][1]
		self.assertTrue(internal.is_internal)
		self.assertEqual(internal.attachments[0]["attachment_type"], "Voice")

		# the internal remark's file is attached to the comment, so the reporter cannot open it
		f = frappe.get_doc("File", voice["file"])
		self.assertEqual(f.attached_to_doctype, "Helpdesk Comment")
		self.assertFalse(frappe.has_permission("File", "read", doc=f, user=STAFF1))
		self.assertTrue(frappe.has_permission("File", "read", doc=f, user=MD))

		with self.assertRaises(frappe.PermissionError):
			as_user(SENIOR, api.get_issue, secret)
		with self.assertRaises(frappe.PermissionError):
			as_user(STAFF1, api.add_comment, name, "sneaky", None, 1)
		with self.assertRaises(frappe.PermissionError):
			as_user(STAFF2, api.add_comment, name, "not mine")

	def test_file_list_hides_confidential_attachments(self):
		photo = stage(STAFF1, jpeg(), "Photo")
		secret = create(STAFF1, visibility=Visibility.MD_ONLY, attachments=[{"file": photo["file"]}])["name"]
		shared_photo = stage(STAFF1, jpeg(), "Photo")
		shared = create(STAFF1, attachments=[{"file": shared_photo["file"]}])["name"]

		def listed(user):
			return set(
				as_user(
					user,
					frappe.get_list,
					"File",
					filters={"attached_to_name": ["in", [secret, shared]]},
					pluck="attached_to_name",
				)
			)

		self.assertEqual(listed(SENIOR), {shared})
		self.assertEqual(listed(MD), {secret, shared})
