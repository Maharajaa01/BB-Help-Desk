"""Mobile push through OneSignal (web push to the installed /bbhelp PWA).

Every in-app notification (``notify.notify``) also goes out as a push when Helpdesk Settings >
"Send push notifications" is on. Staff opt in on their phone; the app then calls
``OneSignal.login(<frappe user>)``, so the OneSignal external_id is the Frappe user name (email).

* Delivery runs in a background job after the transaction commits: a slow or failing OneSignal
  call never blocks or rolls back the action that caused it, and a rolled-back action sends nothing.
* People who never turned notifications on simply have no subscription; OneSignal skips them.
* The text is the same subject the in-app inbox shows (callers already keep it safe to show).
"""

import frappe
import requests
from frappe.utils import get_url

API_URL = "https://api.onesignal.com/notifications?c=push"
TIMEOUT = 15
MAX_ALIASES = 2000  # OneSignal's limit per request
TITLE = "BB Helpdesk"


def get_config() -> frappe._dict | None:
	"""App ID + key when push is switched on and configured, else None."""
	settings = frappe.get_cached_doc("Helpdesk Settings")
	if not settings.get("enable_push") or not settings.get("onesignal_app_id"):
		return None
	key = settings.get_password("onesignal_api_key", raise_exception=False)
	if not key:
		return None
	return frappe._dict(app_id=settings.onesignal_app_id.strip(), api_key=key.strip())


def public_config() -> dict | None:
	"""What the app needs to subscribe this device (never the API key)."""
	settings = frappe.get_cached_doc("Helpdesk Settings")
	if not settings.get("enable_push") or not settings.get("onesignal_app_id"):
		return None
	return {"app_id": settings.onesignal_app_id.strip()}


def send(users, body: str, link: str, topic: str | None = None, key: str | None = None):
	"""Queue one push to ``users`` (Frappe user names), opening ``link`` (an app path) on tap."""
	users = sorted({u for u in users or [] if u})
	if not users or not get_config():
		return
	frappe.enqueue(
		"bbhelp_desk.services.push.deliver",
		queue="short",
		enqueue_after_commit=True,
		users=users,
		body=frappe.utils.strip_html_tags(body or "")[:400],
		url=get_url(link),
		topic=topic,
		key=key,
	)


def deliver(users, body, url, topic=None, key=None):
	config = get_config()
	if not config:
		return
	icon = get_url("/assets/bbhelp_desk/bbhelp/icons/icon-192.png")
	for i in range(0, len(users), MAX_ALIASES):
		chunk = users[i : i + MAX_ALIASES]
		payload = {
			"app_id": config.app_id,
			"target_channel": "push",
			"include_aliases": {"external_id": chunk},
			"headings": {"en": TITLE},
			"contents": {"en": body},
			"web_url": url,
			"chrome_web_icon": icon,
			"firefox_icon": icon,
		}
		if topic:
			# a newer push about the same issue/idea replaces the older one on the phone
			payload["web_push_topic"] = topic[:64]
		if key:
			# OneSignal drops a repeat with the same key (job retries), for 30 days
			payload["idempotency_key"] = _uuid(f"{key}:{i}:{','.join(chunk)}")
		_post(config, payload)


def _post(config, payload):
	try:
		r = requests.post(
			API_URL,
			json=payload,
			headers={"Authorization": f"Key {config.api_key}", "Content-Type": "application/json"},
			timeout=TIMEOUT,
		)
	except requests.RequestException as e:
		frappe.log_error(title="BB Helpdesk push failed", message=str(e))
		return None
	data = _json(r)
	if r.status_code >= 400 or (data.get("errors") and not _only_unsubscribed(data)):
		frappe.log_error(
			title="BB Helpdesk push rejected",
			message=f"HTTP {r.status_code}\n{frappe.as_json(data or r.text[:2000])}",
		)
	return data


def _only_unsubscribed(data) -> bool:
	"""Recipients without a subscribed device are normal (they never turned push on)."""
	errors = data.get("errors")
	if isinstance(errors, dict):
		return set(errors) <= {"invalid_aliases", "invalid_player_ids", "invalid_external_user_ids"}
	return isinstance(errors, list) and all("not subscribed" in str(e).lower() for e in errors)


def _json(r) -> dict:
	try:
		data = r.json()
	except ValueError:
		return {}
	return data if isinstance(data, dict) else {}


def _uuid(text: str) -> str:
	import uuid

	return str(uuid.uuid5(uuid.NAMESPACE_URL, f"bbhelp:{frappe.local.site}:{text}"))


def send_test(user: str) -> dict:
	"""Send a test push to one person straight away (Me > Phone notifications > Send a test)."""
	config = get_config()
	if not config:
		frappe.throw(frappe._("Push notifications are not switched on for this site."))
	data = _post(
		config,
		{
			"app_id": config.app_id,
			"target_channel": "push",
			"include_aliases": {"external_id": [user]},
			"headings": {"en": TITLE},
			"contents": {"en": frappe._("Notifications are working on this device.")},
			"web_url": get_url("/bbhelp"),
		},
	)
	if data is None:
		frappe.throw(frappe._("Could not reach the notification service. Please try again."))
	if not data.get("id"):
		frappe.throw(frappe._("This device isn't registered yet. Wait a few seconds and try again."))
	return {"ok": True}
