"""Photo, voice and PDF uploads.

Flow (keeps issue creation atomic):

1. ``stage_upload`` - the browser uploads each file as soon as it is picked/recorded. It is stored
   as a *private* File in ``Home/Helpdesk``, owned by the uploader and attached to nothing, so only
   the uploader can read it.
2. ``claim_staged`` - when the issue/comment is saved, the listed files are re-checked (owner,
   private, still unattached), turned into attachment rows, and attached to the saved record so
   access follows that record's permissions from then on.
3. ``cleanup_staged_files`` (daily) deletes staged files never claimed within a day.

File types are decided from the file's leading bytes, not its name or the browser's MIME type.
Stored names are random (``bbhd-photo-<hex>.jpg``) so no reporter-chosen filename is kept.

Note: there is no ffprobe on the server, so the 2-minute voice limit is enforced by the
recorder and by the size cap below rather than by decoding audio here.
"""

import secrets
from io import BytesIO

import frappe
from frappe import _
from frappe.utils import add_days, flt, now_datetime

from bbhelp_desk.constants import VOICE_MAX_SECONDS

FOLDER = "Home/Helpdesk"
PHOTO, VOICE, DOCUMENT = "Photo", "Voice", "File"

MAX_BYTES = {PHOTO: 10 * 1024 * 1024, VOICE: 5 * 1024 * 1024, DOCUMENT: 10 * 1024 * 1024}

# (kind, extension) by magic bytes
_FTYP_AUDIO = {b"M4A ", b"mp42", b"mp41", b"isom", b"iso5", b"iso6", b"dash"}
_FTYP_HEIF = {b"heic", b"heix", b"mif1", b"msf1", b"hevc"}


def sniff(content: bytes) -> tuple[str, str] | None:
	head = content[:16]
	if head.startswith(b"\xff\xd8\xff"):
		return PHOTO, "jpg"
	if head.startswith(b"%PDF-"):
		return DOCUMENT, "pdf"
	if head.startswith(b"\x89PNG\r\n\x1a\n"):
		return PHOTO, "png"
	if head[:4] == b"RIFF" and head[8:12] == b"WEBP":
		return PHOTO, "webp"
	if head.startswith(b"\x1a\x45\xdf\xa3"):
		return VOICE, "webm"
	if head.startswith(b"OggS"):
		return VOICE, "ogg"
	if head[4:8] == b"ftyp":
		brand = head[8:12]
		if brand in _FTYP_HEIF:
			return None
		if brand in _FTYP_AUDIO:
			return VOICE, "m4a"
	if head[:3] == b"ID3" or head[:2] in (b"\xff\xfb", b"\xff\xf3", b"\xff\xf2"):
		return VOICE, "mp3"
	return None


EXT_KIND = {"pdf": DOCUMENT, "jpg": PHOTO, "png": PHOTO, "webp": PHOTO, "webm": VOICE, "ogg": VOICE, "m4a": VOICE, "mp3": VOICE}


def kind_from_name(file_name: str) -> str | None:
	return EXT_KIND.get((file_name or "").rsplit(".", 1)[-1].lower())


def _decodes(content: bytes) -> bool:
	"""Frappe re-encodes images on save (EXIF stripping); reject undecodable ones up front."""
	from PIL import Image

	try:
		with Image.open(BytesIO(content)) as img:
			img.load()
		return True
	except Exception:
		return False


def ensure_folder() -> str:
	if not frappe.db.exists("File", FOLDER):
		frappe.get_doc(
			{"doctype": "File", "file_name": FOLDER.split("/")[-1], "is_folder": 1, "folder": "Home"}
		).insert(ignore_permissions=True)
	return FOLDER


def stage_upload(content: bytes, kind: str) -> dict:
	if kind not in (PHOTO, VOICE, DOCUMENT):
		frappe.throw(_("Unknown attachment type."))
	if not content:
		frappe.throw(_("The file is empty."))
	if len(content) > MAX_BYTES[kind]:
		frappe.throw(
			_("This file is too large. The limit is {0} MB.").format(MAX_BYTES[kind] // (1024 * 1024))
		)

	detected = sniff(content)
	if not detected:
		if kind == PHOTO:
			frappe.throw(_("Please choose a JPG, PNG or WebP photo."))
		if kind == DOCUMENT:
			frappe.throw(_("Please choose a PDF document."))
		frappe.throw(_("This audio format is not supported."))
	detected_kind, ext = detected
	if detected_kind != kind:
		frappe.throw(_("The file does not match the expected type ({0}).").format(_(kind)))

	if kind == PHOTO and not _decodes(content):
		frappe.throw(_("This photo could not be read. Please take or choose it again."))

	file = frappe.get_doc(
		{
			"doctype": "File",
			"file_name": f"bbhd-{kind.lower()}-{secrets.token_hex(8)}.{ext}",
			"content": content,
			"is_private": 1,
			"folder": ensure_folder(),
		}
	)
	file.insert(ignore_permissions=True)
	return {"file": file.name, "file_url": file.file_url, "kind": kind}


def claim_staged(
	items,
	max_photos: int,
	max_voice: int,
	user: str | None = None,
	max_documents: int = 0,
	max_voice_seconds: int = VOICE_MAX_SECONDS,
) -> list[dict]:
	"""Validate staged uploads listed by the client and return attachment rows.

	``items``: ``[{"file": <File name>, "duration": <seconds, voice only>}]``.
	Call :func:`attach_files` after the parent record is inserted.
	"""
	user = user or frappe.session.user
	items = frappe.parse_json(items) if items else []
	if not isinstance(items, list):
		frappe.throw(_("Invalid attachments."))

	rows, seen = [], set()
	counts = {PHOTO: 0, VOICE: 0, DOCUMENT: 0}
	for item in items:
		name = (item or {}).get("file") if isinstance(item, dict) else None
		if not name or name in seen:
			continue
		seen.add(name)
		f = frappe.db.get_value(
			"File",
			name,
			["name", "owner", "is_private", "folder", "attached_to_name", "file_url", "file_name"],
			as_dict=True,
		)
		if not f or f.owner != user or not f.is_private or f.folder != FOLDER or f.attached_to_name:
			frappe.throw(_("One of the attachments is no longer available. Please add it again."))

		kind = kind_from_name(f.file_name)
		if not kind:
			frappe.throw(_("One of the attachments has an unsupported type."))
		counts[kind] += 1

		duration = None
		if kind == VOICE:
			duration = round(flt(item.get("duration")), 1)
			if duration > max_voice_seconds + 2:
				frappe.throw(_("Audio can be at most {0} minutes.").format(max_voice_seconds // 60))
			duration = max(0.0, min(duration, float(max_voice_seconds)))

		rows.append(
			{
				"attachment_type": kind,
				"file_url": f.file_url,
				"file_name": f.name,  # File record name, used to attach after insert
				"duration": duration,
				"uploaded_by": user,
				"uploaded_on": now_datetime(),
			}
		)

	if counts[PHOTO] > max_photos:
		frappe.throw(_("You can add up to {0} photos.").format(max_photos))
	if counts[VOICE] > max_voice:
		frappe.throw(_("You can add only {0} voice note or audio clip.").format(max_voice))
	if counts[DOCUMENT] > max_documents:
		frappe.throw(_("You can add up to {0} PDF documents here.").format(max_documents))
	return rows


def attach_files(rows: list[dict], doctype: str, name: str):
	for row in rows:
		frappe.db.set_value(
			"File",
			row["file_name"],
			{"attached_to_doctype": doctype, "attached_to_name": name},
			update_modified=False,
		)


def cleanup_staged_files():
	"""Daily: delete staged uploads that were never attached."""
	cutoff = add_days(now_datetime(), -1)
	names = frappe.get_all(
		"File",
		filters={
			"folder": FOLDER,
			"is_folder": 0,
			"attached_to_name": ["is", "not set"],
			"creation": ["<", cutoff],
		},
		pluck="name",
		limit=500,
	)
	for name in names:
		frappe.delete_doc("File", name, ignore_permissions=True, force=True)
