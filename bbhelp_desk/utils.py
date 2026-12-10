"""Small helpers shared by controllers and services."""

import frappe
from frappe.utils import add_days, add_to_date, get_datetime, getdate

WEEKDAYS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")


def get_settings():
	return frappe.get_cached_doc("Helpdesk Settings")


def setting_int(fieldname: str, fallback: int) -> int:
	value = get_settings().get(fieldname)
	try:
		value = int(value)
	except (TypeError, ValueError):
		return fallback
	return value if value > 0 else fallback


def employee_for_user(user: str) -> frappe._dict | None:
	"""Active Employee linked to ``user`` (HRMS), or None."""
	if not user or user in ("Guest", "Administrator"):
		return None
	if not frappe.db.exists("DocType", "Employee"):
		return None
	return frappe.db.get_value(
		"Employee",
		{"user_id": user, "status": "Active"},
		["name", "employee_name", "department", "designation"],
		as_dict=True,
		order_by="creation desc",
	)


def _employee_names(users) -> dict[str, str]:
	"""{user: employee_name} for users linked to an Active Employee (HRMS)."""
	users = [u for u in users if u and u not in ("Guest", "Administrator")]
	if not users or not frappe.db.exists("DocType", "Employee"):
		return {}
	out = {}
	# oldest first so the newest Employee record wins, matching employee_for_user
	for r in frappe.get_all(
		"Employee",
		filters={"user_id": ["in", users], "status": "Active"},
		fields=["user_id", "employee_name"],
		order_by="creation asc",
	):
		if (r.employee_name or "").strip():
			out[r.user_id] = r.employee_name.strip()
	return out


def _name_cache() -> dict:
	"""Per-request {user: display name}; frappe.local is reset for every request/job."""
	if not getattr(frappe.local, "bbhd_display_names", None):
		frappe.local.bbhd_display_names = {}
	return frappe.local.bbhd_display_names


def full_name(user: str | None) -> str | None:
	"""Display name: the Employee's employee_name, else the User's full name."""
	if not user:
		return None
	cache = _name_cache()
	if user not in cache:
		cache[user] = _employee_names([user]).get(user) or frappe.utils.get_fullname(user)
	return cache[user]


def display_names(users) -> dict[str, str]:
	"""Batch ``full_name`` for many users (one Employee + one User query)."""
	users = [u for u in dict.fromkeys(users) if u]
	cache = _name_cache()
	missing = [u for u in users if u not in cache]
	if missing:
		emp = _employee_names(missing)
		fallback = dict(frappe.get_all("User", filters={"name": ["in", missing]}, fields=["name", "full_name"], as_list=True))
		for u in missing:
			cache[u] = emp.get(u) or (fallback.get(u) or "").strip() or u
	return {u: cache[u] for u in users}


def named_users(users) -> list[dict]:
	"""[{user, name}] for enabled users, named by employee_name, sorted by name."""
	enabled = frappe.get_all("User", filters={"name": ["in", list(users) or [""]], "enabled": 1}, pluck="name")
	names = display_names(enabled)
	return sorted((frappe._dict(user=u, name=names[u]) for u in enabled), key=lambda r: r["name"].lower())


def add_hours(dt, hours: int):
	return add_to_date(get_datetime(dt), hours=hours)


def add_minutes(dt, minutes: int):
	return add_to_date(get_datetime(dt), minutes=minutes)


def seconds_between(start, end) -> float | None:
	if not start or not end:
		return None
	return max(0.0, (get_datetime(end) - get_datetime(start)).total_seconds())


def next_review_date(from_date=None):
	"""Next occurrence (today included) of the weekly review day from settings."""
	day = get_settings().get("weekly_review_day") or "Monday"
	target = WEEKDAYS.index(day) if day in WEEKDAYS else 0
	d = getdate(from_date)
	return add_days(d, (target - d.weekday()) % 7)
