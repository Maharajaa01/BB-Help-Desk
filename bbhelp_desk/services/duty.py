"""Street duty: staff standing along the street while students leave, plus optional rounds.

Rules (all enforced here; no helpdesk role has DocType access to the duty DocTypes):

* every timing has its own fixed standing team (Duty Settings "members" whose ``leave_time``
  is that timing's start, in order); a person may be in more than one timing's team. The team
  stands at the standing points (Duty Settings "posts", in street order). Positions rotate by
  day: each day the timing's team moves on by one place, so nobody always gets the same point.
  The member marked "at gate" in a timing always stands at the tuition gate and does not rotate;
* how many staff stand in a timing (1 to ``MAX_STANDING``) and, when that is fewer than the
  points, which points, are set per timing in Duty Settings (used by the automatic list) and
  asked again when management allocates a list by hand;
* each active timing (Duty Slot) gets one Duty Roster per day, made automatically
  ``generate_before_minutes`` before it starts (cron every 5 minutes, and whenever the screen
  is opened). The configured team is always allocated; whether they came is read live from
  the day's attendance (submitted Attendance with status Present), so a member who checks in
  late stops showing as absent by themselves;
* when a team member is absent, management picks a replacement for that day only (Duty
  Substitute). It applies to that member's points in every timing of the day (of the timings
  they are in) that is not over yet, including timings allocated later. The next day the configured member is back;
* bike round (a rider and a pillion) and walking round (up to two people) are optional: not
  needed every day. Management sets them on a timing's list, or plans them ahead (Duty Round
  Plan) for today or a later date and one or more timings before the list is made; the plan's
  people are added when the list is made. Anyone active and not standing in that timing;
* the Duty screen is for the team, the day's replacements and round staff, and management.
  Staff confirm "I have reached" for their own duty only, from ``reach_before_minutes``
  before the start until the duty ends; the phone's location is stored when given (shown to
  management only). Management can mark or unmark anyone and swap two standing positions.
"""

import json
from datetime import datetime, timedelta

import frappe
from frappe import _
from frappe.utils import cint, flt, get_datetime, get_time, getdate, now_datetime

from bbhelp_desk import permissions
from bbhelp_desk.bb_help_desk.doctype.duty_round_plan.duty_round_plan import PEOPLE as PLAN_PEOPLE
from bbhelp_desk.bb_help_desk.doctype.duty_round_plan.duty_round_plan import round_plan_name
from bbhelp_desk.bb_help_desk.doctype.duty_roster.duty_roster import roster_name
from bbhelp_desk.bb_help_desk.doctype.duty_substitute.duty_substitute import substitute_name
from bbhelp_desk.services import notify

SETTINGS = "Duty Settings"
ROSTER = "Duty Roster"
SUBSTITUTE = "Duty Substitute"
PLAN = "Duty Round Plan"
STANDING, BIKE, PILLION, WALKING = "Standing", "Bike Rider", "Pillion", "Walking"
ROUND_TYPES = (BIKE, PILLION, WALKING)
# Attendance statuses that count as "here today"
PRESENT_STATUSES = ("Present",)
UPCOMING, OPEN, OVER = "upcoming", "open", "over"
# each kind has its own picture on the Duty screen's street map
LANDMARK_KINDS = ("Shop", "Grocery", "Juice", "Tailor", "Food", "Dog House", "Tuition", "Hostel", "House", "Other")
MAX_LANDMARKS = 30
MAX_POSTS, MAX_SLOTS, MAX_MEMBERS, MAX_WALKERS = 15, 10, 30, 2
# at most this many staff stand in one timing
MAX_STANDING = 5
MAX_REPORT_DAYS = 92


# ---------------------------------------------------------------------------- access
def _settings():
	# not the cached doc: the rotation step changes all day
	return frappe.get_doc(SETTINGS)


def _today():
	return now_datetime().date()


def member_users() -> set[str]:
	"""Users of the configured standing teams (all timings)."""
	return set(
		frappe.get_all(
			"Duty Member",
			filters={"parenttype": SETTINGS, "is_active": 1, "user": ["is", "set"]},
			pluck="user",
		)
	)


def duty_users(day=None) -> set[str]:
	"""Everyone on street duty on ``day``: the team, that day's replacements and round staff."""
	day = getdate(day) if day else _today()
	users = member_users()
	users |= set(
		frappe.get_all(
			"Duty Assignment",
			filters={"parenttype": ROSTER, "parent": ["like", f"DUTY-{day.isoformat()}-%"], "user": ["is", "set"]},
			pluck="user",
		)
	)
	users |= set(frappe.get_all(SUBSTITUTE, filters={"duty_date": day, "substitute_user": ["is", "set"]}, pluck="substitute_user"))
	users |= _plan_users({"duty_date": day})
	return users


def _plan_users(filters) -> set[str]:
	employees = {e for p in frappe.get_all(PLAN, filters=filters, fields=list(PLAN_PEOPLE)) for e in p.values() if e}
	if not employees:
		return set()
	return set(frappe.get_all("Employee", filters={"name": ["in", list(employees)], "user_id": ["is", "set"]}, pluck="user_id"))


def access(user: str | None = None) -> dict:
	user = user or frappe.session.user
	# someone with a round planned for a later day can open the screen to see it
	member = user in duty_users() or user in _plan_users({"duty_date": [">", _today()]})
	return {"member": member, "manage": permissions.is_management(user)}


def _require_access() -> dict:
	acc = access()
	if not (acc["member"] or acc["manage"]):
		frappe.throw(_("The duty screen is only for staff on street duty."), frappe.PermissionError)
	return acc


def _require_manage():
	if not permissions.is_management():
		frappe.throw(_("Only the MD, Senior Manager or Manager can change duties."), frappe.PermissionError)


def can_see_photo(viewer: str, user: str) -> bool:
	"""Staff on duty today see each other's photos on the street view."""
	users = duty_users()
	return viewer in users and user in users


# ---------------------------------------------------------------------------- allocation
def present_employees(day, employees) -> set[str]:
	employees = [e for e in employees if e]
	if not employees:
		return set()
	return set(
		frappe.get_all(
			"Attendance",
			filters={
				"employee": ["in", employees],
				"attendance_date": getdate(day),
				"docstatus": 1,
				"status": ["in", PRESENT_STATUSES],
			},
			pluck="employee",
		)
	)


def _key(t) -> str:
	"""A timing's key: its start time as HH:MM."""
	return get_time(t).strftime("%H:%M")


def team(s, leave_time=None) -> list[str]:
	"""The standing team of one timing, in order; without ``leave_time`` everyone in any timing."""
	if leave_time is None:
		return list(dict.fromkeys(m.employee for m in _active(s.members)))
	want = _key(leave_time)
	return [m.employee for m in _active(s.members) if m.leave_time and _key(m.leave_time) == want]


def member_timings(s) -> dict[str, list[str]]:
	"""{employee: [timing keys they stand in]} for the active members."""
	out: dict[str, list[str]] = {}
	for m in _active(s.members):
		if m.leave_time:
			out.setdefault(m.employee, []).append(_key(m.leave_time))
	return out


def gate_member(s, leave_time) -> str | None:
	"""The member who always stands at the tuition gate in this timing (does not rotate)."""
	want = _key(leave_time)
	return next(
		(m.employee for m in _active(s.members) if m.at_gate and m.leave_time and _key(m.leave_time) == want), None
	)


def _lines(value) -> list[str]:
	if isinstance(value, (list, tuple)):
		return [str(v).strip() for v in value if str(v or "").strip()]
	value = (value or "").strip()
	if value.startswith("["):
		return _lines(json.loads(value))
	return [x.strip() for x in value.splitlines() if x.strip()]


def slot_posts(s, slot, staff_count=None, points=None, strict: bool = False) -> list:
	"""The points used in one timing: ``staff_count`` of the active points (all of them, at most
	``MAX_STANDING``, when 0), chosen by name in ``points`` when fewer than all. Without values
	the timing's settings are used. ``strict``: a wrong count or choice is an error (management
	allocating by hand); otherwise the gate and then the first points in street order are used."""
	posts = _active(s.posts)
	if staff_count is None:
		staff_count, points = slot.get("staff_count"), slot.get("points")
	count = cint(staff_count)
	cap = min(MAX_STANDING, len(posts))
	if count <= 0:
		count = cap
	if count > cap:
		if strict:
			frappe.throw(_("At most {0} staff can stand in one timing.").format(cap))
		count = cap
	if count >= len(posts):
		return posts
	labels = set(_lines(points))
	chosen = [p for p in posts if p.post_label in labels]
	if len(chosen) == count:
		return chosen
	if strict:
		frappe.throw(_("Pick {0} points for {0} staff.").format(count))
	return ([p for p in posts if p.is_gate] + [p for p in posts if not p.is_gate])[:count]


def _slot_of(s, leave_time):
	want = _key(leave_time)
	return next((x for x in s.slots if _key(x.leave_time) == want), None) or frappe._dict(leave_time=leave_time)


def day_step(day) -> int:
	"""Rotation of a timing's team on ``day``: one place on every day."""
	return getdate(day).toordinal()


def day_substitutes(day) -> dict[str, str]:
	"""{absent team member: replacement} for ``day``."""
	return dict(frappe.get_all(SUBSTITUTE, filters={"duty_date": getdate(day)}, fields=["employee", "substitute"], as_list=True))


def _row(duty_type, label, employee=None, distance_m=None, substitute_for=None) -> dict:
	return {
		"duty_type": duty_type,
		"post_label": label,
		"distance_m": distance_m,
		"employee": employee,
		"substitute_for": substitute_for,
	}


def plan(posts, members: list[str], step: int, subs: dict | None = None, gate: str | None = None) -> list[dict]:
	"""Standing rows of one timing: the team shifted by ``step`` places, one per point, with the
	day's replacements standing in for absent members. ``gate`` (a member) always stands at the
	tuition gate point and the others rotate over the remaining points."""
	subs = subs or {}
	fixed = {}
	if gate and gate in members:
		gate_idx = next((i for i, p in enumerate(posts) if p.is_gate), None)
		if gate_idx is not None:
			fixed[gate_idx] = gate
			members = [m for m in members if m != gate]
	order = []
	if members:
		k = cint(step) % len(members)
		order = members[k:] + members[:k]
	free = iter(order)
	rows = []
	for i, post in enumerate(posts):
		member = fixed[i] if i in fixed else next(free, None)
		sub = subs.get(member) if member else None
		if sub and (sub in members or sub in fixed.values()):
			# the replacement is already in this timing's team: the point keeps its member
			sub = None
		rows.append(_row(STANDING, post.post_label, sub or member, cint(post.distance_m), member if sub else None))
	return rows


def _active(rows):
	return [r for r in rows if r.is_active]


def _start(day, leave_time) -> datetime:
	return datetime.combine(getdate(day), get_time(leave_time))


def _allocate(s, day, slot, by: str | None = None, rounds: list[dict] | None = None, posts=None):
	"""Create the roster for ``slot`` on ``day``; None if it already exists. ``posts``: the points
	to fill (default: from the timing's settings)."""
	name = roster_name(day, slot.leave_time)
	if frappe.db.exists(ROSTER, name):
		return None
	step = day_step(day)
	if posts is None:
		posts = slot_posts(s, _slot_of(s, slot.leave_time))
	rows = plan(posts, team(s, slot.leave_time), step, day_substitutes(day), gate_member(s, slot.leave_time))
	if rounds is None:
		# rounds planned ahead for this timing (people who ended up standing are left out)
		standing = {r["employee"] for r in rows if r["employee"]}
		rounds = [r for r in planned_rounds(day, slot.leave_time) if r["employee"] not in standing]
	rows += list(rounds)
	doc = frappe.get_doc(
		{
			"doctype": ROSTER,
			"duty_date": getdate(day),
			"leave_time": slot.leave_time,
			"slot_label": slot.slot_label,
			"duty_minutes": cint(slot.duty_minutes) or 30,
			"generated_at": now_datetime(),
			"generated_by": by or frappe.session.user,
			"rotation_before": step,
			"assignments": rows,
		}
	)
	try:
		doc.insert(ignore_permissions=True)
	except frappe.DuplicateEntryError:
		# allocated at the same moment by another request: keep that one
		return None
	_notify(doc, doc.assignments)
	return doc


def ensure_rosters(now=None) -> list[str]:
	"""Allocate today's timings that are due (and not over yet). Safe to call repeatedly."""
	s = _settings()
	# not set up yet (no team): don't make empty lists
	if not s.enabled or not team(s):
		return []
	now = get_datetime(now) if now else now_datetime()
	day = now.date()
	lead = timedelta(minutes=cint(s.generate_before_minutes))
	created = []
	for slot in sorted(_active(s.slots), key=lambda x: get_time(x.leave_time)):
		start = _start(day, slot.leave_time)
		if start - lead > now or start + timedelta(minutes=cint(slot.duty_minutes) or 30) < now:
			continue
		if not team(s, slot.leave_time):
			# no team for this timing: no empty list
			continue
		doc = _allocate(s, day, slot)
		if doc:
			created.append(doc.name)
	return created


def run_schedule():
	"""Cron (every 5 minutes)."""
	if not frappe.db.exists("DocType", SETTINGS):
		return
	try:
		ensure_rosters()
		frappe.db.commit()
	except Exception:
		frappe.db.rollback()
		frappe.log_error(title="bbhelp_desk: duty allocation failed")


# ---------------------------------------------------------------------------- notifications
def _time_label(t) -> str:
	return get_time(t).strftime("%I:%M %p").lstrip("0")


def _what(row) -> str:
	t = row.get("duty_type")
	if t == BIKE:
		return _("Bike round (rider)")
	if t == PILLION:
		return _("Bike round (pillion)")
	if t == WALKING:
		return _("Walking round")
	what = row.get("post_label") or _("Standing duty")
	if row.get("substitute_for"):
		what += " " + _("(for {0})").format(row.get("substitute_for_name") or row.get("substitute_for"))
	return what


def _notify(doc, rows):
	street = frappe.db.get_single_value(SETTINGS, "street_name") or ""
	when = _time_label(doc.leave_time)
	for row in rows:
		if not row.get("employee"):
			continue
		row_user = row.get("user") or frappe.db.get_value("Employee", row.get("employee"), "user_id")
		if not row_user:
			continue
		subject = _("Street duty at {0}: {1}{2}").format(when, _what(row), f", {street}" if street else "")
		key = f"duty:{doc.name}:{row.get('duty_type')}:{row.get('post_label')}:{row_user}"
		notify.notify([row_user], subject, ROSTER, doc.name, "duty_assigned", key)


# ---------------------------------------------------------------------------- reading
def _phase(opens, start, closes, now) -> str:
	if now < opens:
		return UPCOMING
	if now <= closes:
		return OPEN
	return OVER


def _window(s, day, leave_time, duty_minutes):
	start = _start(day, leave_time)
	opens = start - timedelta(minutes=cint(s.reach_before_minutes))
	closes = start + timedelta(minutes=cint(duty_minutes) or 30)
	return start, opens, closes


def _counts(rows, present: set) -> dict:
	filled = [r for r in rows if r.employee]
	standing = [r for r in rows if r.duty_type == STANDING]
	return {
		"total": len(rows),
		"filled": len(filled),
		"vacant": len(rows) - len(filled),
		"reached": sum(1 for r in filled if r.reached),
		"absent": sum(1 for r in filled if r.employee not in present),
		"standing": len(standing),
		"absent_standing": sum(1 for r in standing if r.employee and r.employee not in present),
		"bike": sum(1 for r in rows if r.duty_type in (BIKE, PILLION)),
		"walking": sum(1 for r in rows if r.duty_type == WALKING),
	}


def _photos(users) -> dict:
	from bbhelp_desk.services.tasks import _photos as task_photos

	return task_photos([u for u in users if u])


def _row_out(r, me: str, manage: bool, photos: dict, present: set) -> dict:
	out = {
		"row": r.name,
		"duty_type": r.duty_type,
		"post_label": r.post_label,
		"distance_m": r.distance_m,
		"employee": r.employee,
		"employee_name": r.employee_name,
		"user": r.user,
		"photo": photos.get(r.user) if r.user else None,
		"present": bool(r.employee and r.employee in present),
		"substitute_for": r.substitute_for,
		"substitute_for_name": r.substitute_for_name,
		"manual": bool(r.manual),
		"reached": bool(r.reached),
		"reached_at": r.reached_at,
		"mine": bool(r.user and r.user == me),
		"has_location": r.latitude is not None and r.longitude is not None and bool(r.latitude or r.longitude),
	}
	if manage and out["has_location"]:
		out["location"] = {"lat": r.latitude, "lng": r.longitude, "accuracy_m": r.accuracy_m}
	return out


def _roster_out(doc, s, now, me, manage, photos, present) -> dict:
	start, opens, closes = _window(s, doc.duty_date, doc.leave_time, doc.duty_minutes)
	return {
		"name": doc.name,
		"duty_date": doc.duty_date,
		"leave_time": str(doc.leave_time),
		"time_label": _time_label(doc.leave_time),
		"end_label": _time_label(closes.time()),
		"slot_label": doc.slot_label,
		"duty_minutes": doc.duty_minutes,
		"opens_at": opens,
		"closes_at": closes,
		"phase": _phase(opens, start, closes, now),
		"generated_at": doc.generated_at,
		"counts": _counts(doc.assignments, present),
		"rows": [_row_out(r, me, manage, photos, present) for r in doc.assignments],
	}


def _day_rosters(day) -> list:
	return [
		frappe.get_doc(ROSTER, n)
		for n in frappe.get_all(ROSTER, filters={"duty_date": getdate(day)}, pluck="name", order_by="leave_time asc")
	]


def _posts_out(s) -> list[dict]:
	return [
		{
			"post_label": p.post_label,
			"distance_m": cint(p.distance_m),
			"landmark": p.landmark,
			"is_gate": bool(p.is_gate),
			"side": p.side or "Right",
			"position_pct": cint(p.position_pct),
		}
		for p in _active(s.posts)
	]


def _landmarks_out(s) -> list[dict]:
	"""Buildings drawn beside the street on the Duty screen, as on management's map."""
	return [
		{"label": x.label, "kind": x.kind or "Shop", "side": x.side or "Right", "position_pct": cint(x.position_pct)}
		for x in s.get("landmarks") or []
	]


def _positions(s, leave_time, day) -> list[dict]:
	"""Who of the timing's team stands where on ``day`` (configured people, not replacements)."""
	members = team(s, leave_time)
	if not members:
		return []
	posts = slot_posts(s, _slot_of(s, leave_time))
	return [
		{"post_label": r["post_label"], "employee": r["employee"]}
		for r in plan(posts, members, day_step(day), None, gate_member(s, leave_time))
	]


def view(date: str | None = None, leave_time: str | None = None) -> dict:
	acc = _require_access()
	me, manage = frappe.session.user, acc["manage"]
	now = now_datetime()
	today = now.date()
	# staff only ever see today's duties
	day = getdate(date) if (manage and date) else today
	if day == today:
		ensure_rosters(now)
	s = _settings()

	docs = _day_rosters(day)
	by_time = {get_time(d.leave_time).strftime("%H:%M"): d for d in docs}
	users = {r.user for d in docs for r in d.assignments if r.user}
	photos = _photos(users)
	members = _active(s.members)
	present = present_employees(day, {r.employee for d in docs for r in d.assignments} | {m.employee for m in members})

	plans = {get_time(p.leave_time).strftime("%H:%M"): p for p in _day_plans(day)} if manage else {}
	slots = []
	keys = set(by_time)
	if day >= today:
		keys |= {get_time(x.leave_time).strftime("%H:%M") for x in _active(s.slots)}
	settings_slots = {get_time(x.leave_time).strftime("%H:%M"): x for x in s.slots}
	lead = timedelta(minutes=cint(s.generate_before_minutes))
	for key in sorted(keys):
		doc = by_time.get(key)
		src = doc or settings_slots[key]
		start, opens, closes = _window(s, day, src.leave_time, src.duty_minutes)
		slots.append(
			{
				"key": key,
				"time_label": _time_label(src.leave_time),
				"end_label": _time_label(closes.time()),
				"slot_label": src.slot_label,
				"roster": doc.name if doc else None,
				"allocate_at": start - lead,
				"phase": _phase(opens, start, closes, now),
				"counts": _counts(doc.assignments, present) if doc else None,
				"mine": bool(doc and any(r.user == me for r in doc.assignments)),
				# management: the timing's rounds, from its list or, before the list, the plan
				"rounds": (_rounds_of(doc) if doc else _plan_rounds_out(plans.get(key))) if manage else None,
				"rounds_planned": bool(manage and not doc and plans.get(key)),
				# management: the points the timing's settings use (prefill for allocating by hand)
				"default_points": (
					[p.post_label for p in slot_posts(s, settings_slots[key])] if manage and key in settings_slots else None
				),
				# management: how many people are in the timing's standing team
				"team_size": len(team(s, src.leave_time)) if manage else None,
				# management: today's places and people of the timing's team (prefill for "Add staff")
				"positions": _positions(s, src.leave_time, day) if manage else None,
			}
		)

	selected = None
	if leave_time:
		want = get_time(leave_time).strftime("%H:%M")
		selected = next((x for x in slots if x["key"] == want), None)
	if not selected and slots:
		# the timing happening now or next; on a past day the first one
		selected = next((x for x in slots if x["phase"] != OVER), None) or slots[0 if day < today else -1]

	roster = None
	if selected and selected["roster"]:
		roster = _roster_out(by_time[selected["key"]], s, now, me, manage, photos, present)

	out = {
		"place_name": s.place_name or "BB Academy Tuition",
		"street_name": s.street_name or "",
		"street_start": s.street_start or "",
		"street_end": s.street_end or "",
		"date": day,
		"today": today,
		"now": now,
		"can_manage": manage,
		"is_member": acc["member"],
		"enabled": bool(s.enabled),
		"slots": slots,
		"selected": selected["key"] if selected else None,
		"roster": roster,
		"mine": _mine(docs, s, now, me) if day == today else [],
		"posts": _posts_out(s),
		"landmarks": _landmarks_out(s),
		"max_standing": MAX_STANDING,
	}
	if manage:
		member_photos = _photos([m.user for m in members])
		subs = frappe.get_all(
			SUBSTITUTE,
			filters={"duty_date": day},
			fields=["employee", "employee_name", "substitute", "substitute_name"],
			order_by="creation asc",
		)
		timings = member_timings(s)
		labels = {_key(x.leave_time): _time_label(x.leave_time) for x in s.slots}
		seen = set()
		out["team"] = []
		for m in members:
			if m.employee in seen:
				continue
			seen.add(m.employee)
			keys = sorted(timings.get(m.employee, []))
			out["team"].append(
				{
					"employee": m.employee,
					"employee_name": m.employee_name,
					"user": m.user,
					"photo": member_photos.get(m.user) if m.user else None,
					"present": m.employee in present,
					"timings": keys,
					"timing_labels": [labels.get(k, k) for k in keys],
				}
			)
		out["substitutes"] = subs
		out["last_rounds"] = last_rounds()
	else:
		out["planned"] = my_planned_rounds()
	return out


def _mine(docs, s, now, me) -> list[dict]:
	out = []
	for d in docs:
		start, opens, closes = _window(s, d.duty_date, d.leave_time, d.duty_minutes)
		for r in d.assignments:
			if r.user != me:
				continue
			group = (BIKE, PILLION) if r.duty_type in (BIKE, PILLION) else (WALKING,) if r.duty_type == WALKING else ()
			partners = [x.employee_name for x in d.assignments if x.duty_type in group and x.name != r.name and x.employee]
			out.append(
				{
					"roster": d.name,
					"row": r.name,
					"key": get_time(d.leave_time).strftime("%H:%M"),
					"time_label": _time_label(d.leave_time),
					"end_label": _time_label(closes.time()),
					"slot_label": d.slot_label,
					"duty_type": r.duty_type,
					"post_label": r.post_label,
					"distance_m": r.distance_m,
					"substitute_for_name": r.substitute_for_name,
					"partners": partners,
					"reached": bool(r.reached),
					"reached_at": r.reached_at,
					"opens_at": opens,
					"closes_at": closes,
					"phase": _phase(opens, start, closes, now),
				}
			)
	return out


def my_duties() -> dict:
	"""Today's duties of the signed-in staff member (home screen card)."""
	if not access()["member"]:
		return {"member": False, "rows": []}
	now = now_datetime()
	ensure_rosters(now)
	s = _settings()
	return {"member": True, "rows": [r for r in _mine(_day_rosters(now.date()), s, now, frappe.session.user) if r["phase"] != OVER]}


def last_rounds() -> dict:
	"""The most recent bike/walking round people, to prefill the next one."""
	parent = frappe.db.sql(
		"""select parent from `tabDuty Assignment`
		where parenttype=%s and duty_type in %s and ifnull(employee, '') != ''
		order by parent desc limit 1""",
		(ROSTER, ROUND_TYPES),
	)
	out = {"bike_rider": None, "pillion": None, "walkers": []}
	if not parent:
		return out
	for r in frappe.get_all(
		"Duty Assignment",
		filters={"parenttype": ROSTER, "parent": parent[0][0], "duty_type": ["in", ROUND_TYPES]},
		fields=["duty_type", "employee"],
		order_by="idx asc",
	):
		if r.duty_type == BIKE:
			out["bike_rider"] = r.employee
		elif r.duty_type == PILLION:
			out["pillion"] = r.employee
		elif r.employee:
			out["walkers"].append(r.employee)
	return out


# ---------------------------------------------------------------------------- staff action
def _get_row(roster: str, row: str):
	if not frappe.db.exists(ROSTER, roster):
		raise frappe.DoesNotExistError
	doc = frappe.get_doc(ROSTER, roster)
	r = next((x for x in doc.assignments if x.name == row), None)
	if not r:
		raise frappe.DoesNotExistError
	return doc, r


def mark_reached(roster: str, row: str, latitude=None, longitude=None, accuracy=None) -> dict:
	"""The person on this duty says "Place reached"; the time is kept for the reach report."""
	_require_access()
	doc, r = _get_row(roster, row)
	me = frappe.session.user
	if r.user != me:
		frappe.throw(_("You can only confirm your own duty."), frappe.PermissionError)
	if r.reached:
		return {"reached": True, "reached_at": r.reached_at, "place": r.post_label}
	s = _settings()
	now = now_datetime()
	_start_at, opens, closes = _window(s, doc.duty_date, doc.leave_time, doc.duty_minutes)
	if now < opens:
		frappe.throw(_("You can confirm from {0}.").format(opens.strftime("%I:%M %p").lstrip("0")))
	if now > closes:
		frappe.throw(_("This duty is over. Ask your manager to update it."))
	_set_reached(r, True, me, latitude, longitude, accuracy)
	doc.save(ignore_permissions=True)
	return {"reached": True, "reached_at": r.reached_at, "place": r.post_label}


def _set_reached(r, reached: bool, by: str, latitude=None, longitude=None, accuracy=None):
	r.reached = 1 if reached else 0
	if not reached:
		return
	r.reached_at = now_datetime()
	r.reached_by = by
	lat, lng = flt(latitude), flt(longitude)
	if latitude not in (None, "") and longitude not in (None, "") and -90 <= lat <= 90 and -180 <= lng <= 180:
		r.latitude, r.longitude = lat, lng
		r.accuracy_m = min(max(cint(accuracy), 0), 100000) if accuracy not in (None, "") else None


# ---------------------------------------------------------------------------- management
def set_reached(roster: str, row: str, reached) -> dict:
	_require_manage()
	doc, r = _get_row(roster, row)
	if not r.employee:
		frappe.throw(_("Nobody is on this duty."))
	reached = cint(reached) == 1 or reached is True
	if bool(r.reached) != reached:
		_set_reached(r, reached, frappe.session.user)
		doc.save(ignore_permissions=True)
	return {"reached": bool(r.reached)}


def _require_open(doc, s=None):
	s = s or _settings()
	_start_at, _opens, closes = _window(s, doc.duty_date, doc.leave_time, doc.duty_minutes)
	if getdate(doc.duty_date) < _today() or now_datetime() > closes:
		frappe.throw(_("This timing is over and can no longer be changed."))


def _active_employees(employees) -> dict:
	employees = [e for e in employees if e]
	if not employees:
		return {}
	found = dict(
		frappe.get_all(
			"Employee", filters={"name": ["in", employees], "status": "Active"}, fields=["name", "employee_name"], as_list=True
		)
	)
	for e in employees:
		if e not in found:
			frappe.throw(_("{0} is not an active employee.").format(e))
	return found


def swap(roster: str, row: str, other_row: str) -> dict:
	"""Swap the people on two standing points of one timing."""
	_require_manage()
	doc, a = _get_row(roster, row)
	b = next((x for x in doc.assignments if x.name == other_row), None)
	if not b or a.name == b.name:
		raise frappe.DoesNotExistError
	if a.duty_type != STANDING or b.duty_type != STANDING:
		frappe.throw(_("Only standing points can be swapped."))
	_require_open(doc)
	a.employee, b.employee = b.employee, a.employee
	a.substitute_for, b.substitute_for = b.substitute_for, a.substitute_for
	for x in (a, b):
		x.manual = 1
		x.reached = 0
	doc.save(ignore_permissions=True)
	_notify(doc, [x.as_dict() for x in (a, b) if x.employee])
	return {"ok": True}


def replace_for_day(date: str | None, employee: str, substitute: str | None = None) -> dict:
	"""Replace an absent team member for one day (``substitute`` empty: bring them back).

	Changes that member's points in every timing of the day that is not over yet; timings
	allocated later that day use the replacement too. The next day nothing carries over."""
	_require_manage()
	day = getdate(date) if date else _today()
	if day < _today():
		frappe.throw(_("Past days cannot be changed."))
	s = _settings()
	timings = member_timings(s)
	if employee not in timings:
		frappe.throw(_("{0} is not in a standing team.").format(employee))
	substitute = substitute or None
	if substitute:
		if substitute == employee:
			frappe.throw(_("Pick someone else to replace them."))
		names = _active_employees([substitute])
		both = sorted(set(timings[employee]) & set(timings.get(substitute, [])))
		if both:
			frappe.throw(
				_("{0} already stands at {1} in the same timing. Swap positions instead.").format(names[substitute], _time_label(both[0]))
			)
		other = frappe.db.get_value(SUBSTITUTE, {"duty_date": day, "substitute": substitute, "employee": ["!=", employee]}, "employee_name")
		if other:
			frappe.throw(_("{0} is already replacing {1} today.").format(names[substitute], other))

	name = substitute_name(day, employee)
	if substitute:
		if frappe.db.exists(SUBSTITUTE, name):
			doc = frappe.get_doc(SUBSTITUTE, name)
			doc.substitute = substitute
			doc.set_by = frappe.session.user
			doc.save(ignore_permissions=True)
		else:
			frappe.get_doc(
				{"doctype": SUBSTITUTE, "duty_date": day, "employee": employee, "substitute": substitute, "set_by": frappe.session.user}
			).insert(ignore_permissions=True)
	elif frappe.db.exists(SUBSTITUTE, name):
		frappe.delete_doc(SUBSTITUTE, name, ignore_permissions=True, force=True)

	now = now_datetime()
	updated = 0
	for doc in _day_rosters(day):
		_start_at, _opens, closes = _window(s, doc.duty_date, doc.leave_time, doc.duty_minutes)
		if now > closes:
			continue
		changed = []
		for r in doc.assignments:
			if r.duty_type != STANDING:
				continue
			if not (r.substitute_for == employee or (r.employee == employee and not r.substitute_for)):
				continue
			new = substitute or employee
			if new == r.employee:
				continue
			clash = next((x for x in doc.assignments if x.employee == new and x.name != r.name), None)
			if clash:
				frappe.throw(
					_("{0} already has a duty at {1} ({2}).").format(
						clash.employee_name or new, _time_label(doc.leave_time), _what(clash.as_dict())
					)
				)
			r.employee = new
			r.substitute_for = employee if substitute else None
			r.reached = 0
			r.manual = 1
			changed.append(r)
		if changed:
			doc.save(ignore_permissions=True)
			_notify(doc, [x.as_dict() for x in changed])
			updated += 1
	return {"ok": True, "timings_updated": updated}


def _as_list(value) -> list:
	if isinstance(value, str):
		value = value.strip()
		value = json.loads(value) if value.startswith("[") else [value] if value else []
	return [v for v in (value or []) if v]


def set_rounds(roster: str, bike_rider: str | None = None, pillion: str | None = None, walkers=None) -> dict:
	"""Set the optional rounds of one timing: a bike round (rider and pillion) and a walking
	round (up to two people). Empty values remove a round."""
	_require_manage()
	if not frappe.db.exists(ROSTER, roster):
		raise frappe.DoesNotExistError
	doc = frappe.get_doc(ROSTER, roster)
	_require_open(doc)
	_apply_rounds(doc, *_check_round_people(bike_rider, pillion, walkers))
	return {"ok": True}


def _apply_rounds(doc, bike_rider, pillion, walkers, people, names):
	standing = {r.employee for r in doc.assignments if r.duty_type == STANDING and r.employee}
	for p in people:
		if p in standing:
			frappe.throw(_("{0} is standing at a point in this timing.").format(names[p]))

	want = []
	if bike_rider:
		want += [(BIKE, _("Bike round"), bike_rider), (PILLION, _("Bike round"), pillion)]
	want += [(WALKING, _("Walking round"), w) for w in walkers]

	old = {(r.duty_type, r.employee): r for r in doc.assignments if r.duty_type in ROUND_TYPES}
	doc.assignments = [r for r in doc.assignments if r.duty_type not in ROUND_TYPES]
	added = []
	for duty_type, label, employee in want:
		r = old.get((duty_type, employee))
		if r:
			# same person, same job: keep their "reached"
			doc.assignments.append(r)
		else:
			added.append(doc.append("assignments", {"duty_type": duty_type, "post_label": label, "employee": employee, "manual": 1}))
	for i, r in enumerate(doc.assignments, 1):
		r.idx = i
	doc.save(ignore_permissions=True)
	_notify(doc, [x.as_dict() for x in added])


# ---------------------------------------------------------------------------- rounds planned ahead
def _day_plans(day) -> list:
	return frappe.get_all(
		PLAN,
		filters={"duty_date": getdate(day)},
		fields=["name", "leave_time", *PLAN_PEOPLE, *(f"{f}_name" for f in PLAN_PEOPLE)],
		order_by="leave_time asc",
	)


def planned_rounds(day, leave_time) -> list[dict]:
	"""Round rows planned for one timing of one day (none if nothing was planned)."""
	p = frappe.db.get_value(PLAN, round_plan_name(day, leave_time), list(PLAN_PEOPLE), as_dict=True)
	if not p:
		return []
	rows = []
	if p.bike_rider and p.pillion:
		rows += [_row(BIKE, _("Bike round"), p.bike_rider), _row(PILLION, _("Bike round"), p.pillion)]
	rows += [_row(WALKING, _("Walking round"), w) for w in (p.walker_1, p.walker_2) if w]
	for r in rows:
		r["manual"] = 1
	return rows


def _rounds_of(doc) -> dict:
	out = {"bike_rider": None, "pillion": None, "walkers": [], "names": []}
	for r in doc.assignments:
		if r.duty_type not in ROUND_TYPES or not r.employee:
			continue
		if r.duty_type == BIKE:
			out["bike_rider"] = r.employee
		elif r.duty_type == PILLION:
			out["pillion"] = r.employee
		else:
			out["walkers"].append(r.employee)
		out["names"].append(r.employee_name or r.employee)
	return out


def _plan_rounds_out(p) -> dict | None:
	if not p:
		return None
	return {
		"bike_rider": p.bike_rider,
		"pillion": p.pillion,
		"walkers": [w for w in (p.walker_1, p.walker_2) if w],
		"names": [p.get(f"{f}_name") or p.get(f) for f in PLAN_PEOPLE if p.get(f)],
	}


def my_planned_rounds() -> list[dict]:
	"""The signed-in person's rounds planned for today (before the list is made) and later days."""
	emp = frappe.db.get_value("Employee", {"user_id": frappe.session.user}, "name")
	if not emp:
		return []
	today = _today()
	out = []
	for p in frappe.get_all(
		PLAN,
		filters={"duty_date": [">=", today]},
		or_filters={f: emp for f in PLAN_PEOPLE},
		fields=["duty_date", "leave_time", "slot_label", *PLAN_PEOPLE, *(f"{f}_name" for f in PLAN_PEOPLE)],
		order_by="duty_date asc, leave_time asc",
		limit=20,
	):
		# today's timings that already have their list show as a normal duty instead
		if getdate(p.duty_date) == today and frappe.db.exists(ROSTER, roster_name(p.duty_date, p.leave_time)):
			continue
		if emp in (p.bike_rider, p.pillion):
			what, partner = (BIKE if emp == p.bike_rider else PILLION), (p.pillion_name if emp == p.bike_rider else p.bike_rider_name)
		else:
			what, partner = WALKING, p.walker_2_name if emp == p.walker_1 else p.walker_1_name
		out.append(
			{
				"duty_date": p.duty_date,
				"time_label": _time_label(p.leave_time),
				"slot_label": p.slot_label,
				"duty_type": what,
				"partners": [partner] if partner else [],
			}
		)
	return out


def _check_round_people(bike_rider, pillion, walkers) -> tuple:
	bike_rider, pillion = bike_rider or None, pillion or None
	walkers = list(dict.fromkeys(_as_list(walkers)))
	if bool(bike_rider) != bool(pillion):
		frappe.throw(_("Pick both the rider and the pillion for the bike round, or neither."))
	if len(walkers) > MAX_WALKERS:
		frappe.throw(_("At most {0} people go on the walking round.").format(MAX_WALKERS))
	people = [x for x in (bike_rider, pillion, *walkers) if x]
	if len(set(people)) != len(people):
		frappe.throw(_("Pick a different person for each place."))
	names = _active_employees(people)
	return bike_rider, pillion, walkers, people, names


def _sure_to_stand(s, day, leave_time) -> set[str]:
	"""People who will certainly stand at a point in one timing of ``day``: with at least as
	many points as that timing's team members, the whole team (or their replacement) stands."""
	members = team(s, leave_time)
	if not members or len(slot_posts(s, _slot_of(s, leave_time))) < len(members):
		return set()
	subs = day_substitutes(day)
	return {subs.get(m) or m for m in members}


def plan_rounds(date: str | None, leave_times, bike_rider: str | None = None, pillion: str | None = None, walkers=None) -> dict:
	"""Set the bike and walking rounds of one or more timings of one day, today or later, as
	and when they are needed. A timing whose list is already made is changed directly; the
	others keep the plan until their list is made. Empty values remove the rounds."""
	_require_manage()
	day = getdate(date) if date else _today()
	today = _today()
	if day < today:
		frappe.throw(_("Past days cannot be changed."))
	times = list(dict.fromkeys(get_time(t).strftime("%H:%M") for t in _as_list(leave_times)))
	if not times:
		frappe.throw(_("Pick at least one timing."))
	bike_rider, pillion, walkers, people, names = _check_round_people(bike_rider, pillion, walkers)

	s = _settings()
	slots = {get_time(x.leave_time).strftime("%H:%M"): x for x in _active(s.slots)}
	now = now_datetime()
	targets = []
	for t in times:
		name = roster_name(day, t)
		if frappe.db.exists(ROSTER, name):
			doc = frappe.get_doc(ROSTER, name)
			_require_open(doc, s)
			targets.append((t, doc, None))
			continue
		slot = slots.get(t)
		if not slot:
			frappe.throw(_("No active timing at {0}.").format(_time_label(t)))
		_start_at, _opens, closes = _window(s, day, slot.leave_time, slot.duty_minutes)
		if now > closes:
			frappe.throw(_("The {0} timing is over.").format(_time_label(slot.leave_time)))
		sure = _sure_to_stand(s, day, slot.leave_time)
		for p in people:
			if p in sure:
				frappe.throw(_("{0} stands at a point in the {1} timing.").format(names[p], _time_label(slot.leave_time)))
		targets.append((t, None, slot))

	updated = planned = 0
	for t, doc, slot in targets:
		if doc:
			_apply_rounds(doc, bike_rider, pillion, walkers, people, names)
			updated += 1
		else:
			_save_plan(day, slot, bike_rider, pillion, walkers)
			planned += 1
	return {"ok": True, "lists_updated": updated, "planned": planned}


def _save_plan(day, slot, bike_rider, pillion, walkers):
	name = round_plan_name(day, slot.leave_time)
	values = {
		"bike_rider": bike_rider,
		"pillion": pillion,
		"walker_1": walkers[0] if walkers else None,
		"walker_2": walkers[1] if len(walkers) > 1 else None,
	}
	if not any(values.values()):
		if frappe.db.exists(PLAN, name):
			frappe.delete_doc(PLAN, name, ignore_permissions=True, force=True)
		return
	if frappe.db.exists(PLAN, name):
		doc = frappe.get_doc(PLAN, name)
		doc.update(values)
	else:
		doc = frappe.get_doc({"doctype": PLAN, "duty_date": getdate(day), "leave_time": slot.leave_time, **values})
	doc.slot_label = slot.slot_label
	doc.set_by = frappe.session.user
	doc.save(ignore_permissions=True)

	when = _("{0} at {1}").format(getdate(day).strftime("%a %d %b"), _time_label(slot.leave_time))
	street = frappe.db.get_single_value(SETTINGS, "street_name") or ""
	for duty_type, field in ((BIKE, "bike_rider"), (PILLION, "pillion"), (WALKING, "walker_1"), (WALKING, "walker_2")):
		employee = values[field]
		user = employee and frappe.db.get_value("Employee", employee, "user_id")
		if not user:
			continue
		subject = _("Street duty planned for {0}: {1}{2}").format(when, _what({"duty_type": duty_type}), f", {street}" if street else "")
		notify.notify([user], subject, PLAN, doc.name, "duty_assigned", f"duty-plan:{doc.name}:{duty_type}:{employee}")


def people(date: str | None = None) -> list[dict]:
	"""Active employees for picking a replacement or round staff, present ones first."""
	_require_manage()
	day = getdate(date) if date else _today()
	rows = frappe.get_all(
		"Employee",
		filters={"status": "Active"},
		fields=["name as employee", "employee_name", "designation", "user_id"],
		order_by="employee_name asc",
	)
	present = present_employees(day, [r.employee for r in rows])
	timings = member_timings(_settings())
	for r in rows:
		r["present"] = r.employee in present
		r["in_team"] = r.employee in timings
		r["timings"] = sorted(timings.get(r.employee, []))
	rows.sort(key=lambda r: (not r["present"], (r.employee_name or "").lower()))
	return rows


def allocate_now(leave_time: str, staff_count=None, points=None) -> dict:
	"""Make today's list for a timing before its automatic time (e.g. to plan early), with
	``staff_count`` staff (at most ``MAX_STANDING``) at the chosen ``points``."""
	_require_manage()
	s = _settings()
	want = get_time(leave_time).strftime("%H:%M")
	slot = next((x for x in _active(s.slots) if get_time(x.leave_time).strftime("%H:%M") == want), None)
	if not slot:
		frappe.throw(_("No active timing at {0}.").format(_time_label(want)))
	if not team(s, slot.leave_time):
		frappe.throw(_("Add the standing team for this timing in duty settings first."))
	today = _today()
	if frappe.db.exists(ROSTER, roster_name(today, slot.leave_time)):
		frappe.throw(_("This timing already has its duty list."))
	posts = slot_posts(s, slot, staff_count, points, strict=True) if staff_count not in (None, "") else None
	doc = _allocate(s, today, slot, posts=posts)
	return {"roster": doc.name if doc else roster_name(today, slot.leave_time)}


def staff_timing(leave_time: str, places, allocate: bool = True) -> dict:
	"""Set one timing's staff from the Duty screen: ``places`` = [{post_label, employee}], one per
	place (at most ``MAX_STANDING``). The person at the tuition gate is fixed there; the others
	are stored so that today's list puts everyone exactly where chosen, and from tomorrow they
	move on by one place a day. Today's list for the timing is made (or made again) right away
	unless the timing is over or someone has already reached."""
	_require_manage()
	if isinstance(places, str):
		places = json.loads(places or "[]")
	places = [frappe._dict(p) for p in (places or [])]
	s = _settings()
	want = _key(leave_time)
	slot = next((x for x in s.slots if _key(x.leave_time) == want), None)
	if not slot:
		frappe.throw(_("No timing at {0}.").format(_time_label(want)))
	posts = _active(s.posts)
	cap = min(MAX_STANDING, len(posts))
	if not places:
		frappe.throw(_("Choose at least one place."))
	if len(places) > cap:
		frappe.throw(_("At most {0} staff can stand in one timing.").format(cap))
	by_label = {p.post_label: p for p in posts}
	chosen = {}
	for p in places:
		if p.get("post_label") not in by_label:
			frappe.throw(_("{0} is not a standing place.").format(p.get("post_label")))
		if not p.get("employee"):
			frappe.throw(_("Choose who stands at {0}.").format(p.post_label))
		if p.post_label in chosen:
			frappe.throw(_("{0} is chosen twice.").format(p.post_label))
		chosen[p.post_label] = p.employee
	names = _active_employees(list(chosen.values()))
	if len(set(chosen.values())) != len(chosen):
		frappe.throw(_("Choose a different person for each place."))

	used = [p for p in posts if p.post_label in chosen]  # street order
	gate = next((chosen[p.post_label] for p in used if p.is_gate), None)
	rest = [chosen[p.post_label] for p in used if not p.is_gate]
	today = _today()
	_start_at, _opens, closes = _window(s, today, slot.leave_time, slot.duty_minutes)
	over = now_datetime() > closes
	# store the order so that the next list (today's, or tomorrow's when today's timing is over)
	# puts everyone exactly where chosen
	first_day = today + timedelta(days=1) if over else today
	k = day_step(first_day) % len(rest) if rest else 0
	stored = rest[len(rest) - k :] + rest[: len(rest) - k] if k else rest
	order = ([gate] if gate else []) + stored

	others = [m for m in s.members if not (m.leave_time and _key(m.leave_time) == want)]
	s.set("members", [])
	for m in others:
		s.append("members", {"leave_time": m.leave_time, "employee": m.employee, "at_gate": m.at_gate, "is_active": m.is_active})
	for e in order:
		s.append("members", {"leave_time": f"{want}:00", "employee": e, "at_gate": int(e == gate), "is_active": 1})
	slot.staff_count = len(used)
	slot.points = "\n".join(p.post_label for p in used) if len(used) < len(posts) else ""
	s.save(ignore_permissions=True)

	out = {"ok": True, "roster": None, "allocated": False}
	if not allocate:
		return out
	if over:
		out["note"] = _("Saved. The {0} timing is over for today, so the list is made tomorrow.").format(_time_label(want))
		return out
	name = roster_name(today, slot.leave_time)
	rounds = None
	if frappe.db.exists(ROSTER, name):
		doc = frappe.get_doc(ROSTER, name)
		if any(r.reached for r in doc.assignments):
			out["note"] = _("Saved. Someone has already reached, so today's list was not changed.")
			out["roster"] = name
			return out
		team_now = set(order)
		rounds = [
			_row(r.duty_type, r.post_label, r.employee)
			for r in doc.assignments
			if r.duty_type in ROUND_TYPES and r.employee and r.employee not in team_now
		]
		frappe.delete_doc(ROSTER, name, ignore_permissions=True, force=True)
	doc = _allocate(s, today, slot, rounds=rounds, posts=used)
	out.update(roster=doc.name if doc else name, allocated=bool(doc))
	return out


def set_slot_staff(leave_time: str, staff_count, points=None) -> dict:
	"""Set how many staff stand in a timing, and at which places, from the Duty screen before its
	list is made. Saved on the timing in Duty Settings, so every later list uses it."""
	_require_manage()
	s = _settings()
	want = _key(leave_time)
	slot = next((x for x in s.slots if _key(x.leave_time) == want), None)
	if not slot:
		frappe.throw(_("No timing at {0}.").format(_time_label(want)))
	posts = slot_posts(s, slot, staff_count, points, strict=True)
	count = cint(staff_count)
	slot.staff_count = count
	slot.points = "\n".join(p.post_label for p in posts) if len(posts) < len(_active(s.posts)) else ""
	s.save(ignore_permissions=True)
	return {"ok": True, "points": [p.post_label for p in posts]}


def reallocate(roster: str, staff_count=None, points=None) -> dict:
	"""Make a list nobody has confirmed yet again from the timing's current team and the day's
	replacements, with ``staff_count`` staff at the chosen ``points`` (default: the timing's
	settings). Its bike and walking rounds are kept."""
	_require_manage()
	doc = frappe.get_doc(ROSTER, roster)
	if getdate(doc.duty_date) != _today():
		frappe.throw(_("Only today's duty lists can be allocated again."))
	if any(r.reached for r in doc.assignments):
		frappe.throw(_("Someone has already reached. Change people one by one instead."))
	s = _settings()
	if not team(s, doc.leave_time):
		frappe.throw(_("This timing has no standing team in duty settings."))
	posts = slot_posts(s, None, staff_count, points, strict=True) if staff_count not in (None, "") else None
	slot = frappe._dict(leave_time=doc.leave_time, slot_label=doc.slot_label, duty_minutes=doc.duty_minutes)
	rounds = [
		_row(r.duty_type, r.post_label, r.employee) for r in doc.assignments if r.duty_type in ROUND_TYPES and r.employee
	]
	frappe.delete_doc(ROSTER, doc.name, ignore_permissions=True, force=True)
	members = set(team(s, doc.leave_time))
	new = _allocate(s, doc.duty_date, slot, rounds=[r for r in rounds if r["employee"] not in members], posts=posts)
	return {"roster": new.name if new else None}


# ---------------------------------------------------------------------------- settings
def today_positions(s, leave_time) -> list[dict]:
	"""Who stands where in one timing today (today's replacements included)."""
	members = team(s, leave_time)
	if not members:
		return []
	names = {m.employee: m.employee_name or m.employee for m in _active(s.members)}
	subs = day_substitutes(_today())
	sub_names = dict(
		frappe.get_all("Employee", filters={"name": ["in", list(subs.values()) or [""]]}, fields=["name", "employee_name"], as_list=True)
	)
	out = []
	posts = slot_posts(s, _slot_of(s, leave_time))
	for r in plan(posts, members, day_step(_today()), subs, gate_member(s, leave_time)):
		out.append(
			{
				"post_label": r["post_label"],
				"employee_name": sub_names.get(r["employee"]) if r["substitute_for"] else names.get(r["employee"]),
				"for_name": names.get(r["substitute_for"]) if r["substitute_for"] else None,
			}
		)
	return out


def get_settings() -> dict:
	_require_manage()
	s = _settings()
	designations = dict(
		frappe.get_all(
			"Employee",
			filters={"name": ["in", [m.employee for m in s.members] or [""]]},
			fields=["name", "designation"],
			as_list=True,
		)
	)
	return {
		"enabled": bool(s.enabled),
		"place_name": s.place_name or "",
		"street_name": s.street_name or "",
		"street_start": s.street_start or "",
		"street_end": s.street_end or "",
		"generate_before_minutes": cint(s.generate_before_minutes),
		"reach_before_minutes": cint(s.reach_before_minutes),
		"slots": [
			{
				"slot_label": x.slot_label,
				"leave_time": _key(x.leave_time),
				"duty_minutes": cint(x.duty_minutes),
				"staff_count": cint(x.staff_count),
				"points": _lines(x.points),
				"is_active": bool(x.is_active),
				"members": [
					{
						"employee": m.employee,
						"employee_name": m.employee_name,
						"designation": designations.get(m.employee),
						"has_user": bool(m.user),
						"at_gate": bool(m.at_gate),
						"is_active": bool(m.is_active),
					}
					for m in s.members
					if m.leave_time and _key(m.leave_time) == _key(x.leave_time)
				],
				"today_positions": today_positions(s, x.leave_time),
			}
			for x in s.slots
		],
		"posts": [
			{
				"post_label": x.post_label,
				"distance_m": cint(x.distance_m),
				"landmark": x.landmark or "",
				"is_gate": bool(x.is_gate),
				"side": x.side or "Right",
				"position_pct": cint(x.position_pct),
				"is_active": bool(x.is_active),
			}
			for x in s.posts
		],
		"landmarks": _landmarks_out(s),
		"max_standing": MAX_STANDING,
		"employees": employee_options(),
	}


def employee_options() -> list[dict]:
	_require_manage()
	return frappe.get_all(
		"Employee",
		filters={"status": "Active"},
		fields=["name as employee", "employee_name", "designation", "user_id"],
		order_by="employee_name asc",
	)


def _text(value, limit=140) -> str:
	return (str(value or "")).strip()[:limit]


def save_settings(data) -> dict:
	_require_manage()
	if isinstance(data, str):
		data = json.loads(data or "{}")
	data = frappe._dict(data or {})

	slots = [frappe._dict(x) for x in (data.get("slots") or [])]
	posts = [frappe._dict(x) for x in (data.get("posts") or [])]
	landmarks = [frappe._dict(x) for x in (data.get("landmarks") or [])]
	if len(landmarks) > MAX_LANDMARKS:
		frappe.throw(_("At most {0} landmarks.").format(MAX_LANDMARKS))
	for x in landmarks:
		if not _text(x.get("label")):
			frappe.throw(_("Every landmark needs a name."))
	if len(slots) > MAX_SLOTS:
		frappe.throw(_("At most {0} timings.").format(MAX_SLOTS))
	if len(posts) > MAX_POSTS:
		frappe.throw(_("At most {0} standing points.").format(MAX_POSTS))

	active = set(frappe.get_all("Employee", filters={"status": "Active"}, pluck="name"))
	members = []
	times = set()
	for x in slots:
		if not _text(x.get("slot_label")) or not x.get("leave_time"):
			frappe.throw(_("Every timing needs a name and a start time."))
		try:
			key = _key(x.get("leave_time"))
		except Exception:
			frappe.throw(_("{0} is not a valid time.").format(x.get("leave_time")))
		if key in times:
			frappe.throw(_("Two timings start at {0}.").format(_time_label(key)))
		times.add(key)
		# each timing has its own standing team
		slot_members = [frappe._dict(m) for m in (x.get("members") or [])]
		if len(slot_members) > MAX_MEMBERS:
			frappe.throw(_("At most {0} team members in one timing.").format(MAX_MEMBERS))
		if sum(1 for m in slot_members if m.get("at_gate") and m.get("is_active", True)) > 1:
			frappe.throw(_("Only one person can be fixed at the gate in the {0} timing.").format(_text(x.slot_label)))
		seen = set()
		for m in slot_members:
			if m.get("employee") not in active:
				frappe.throw(_("{0} is not an active employee.").format(m.get("employee")))
			if m.employee in seen:
				frappe.throw(_("{0} is twice in the {1} team.").format(m.get("employee_name") or m.employee, _text(x.slot_label)))
			seen.add(m.employee)
			members.append(
				{
					"leave_time": f"{key}:00",
					"employee": m.employee,
					"at_gate": 1 if m.get("at_gate") else 0,
					"is_active": 1 if m.get("is_active", True) else 0,
				}
			)
	for x in posts:
		if not _text(x.get("post_label")):
			frappe.throw(_("Every standing point needs a name."))
	if sum(1 for x in posts if x.get("is_gate")) > 1:
		frappe.throw(_("Only one point can be the tuition gate."))
	# how many staff stand in each timing, and at which points when fewer than all
	active_posts = [_text(x.post_label, 60) for x in posts if x.get("is_active", True)]
	cap = min(MAX_STANDING, len(active_posts))
	for x in slots:
		count = cint(x.get("staff_count"))
		if count < 0 or count > cap:
			frappe.throw(_("{0}: at most {1} staff can stand.").format(_text(x.slot_label), cap))
		chosen = [p for p in active_posts if p in set(_lines(x.get("points")))]
		need = count or cap
		if need < len(active_posts):
			if len(chosen) != need:
				# places renamed or switched off here: keep the ones still there (the count follows);
				# staff and places are set per timing on the Duty screen
				count = len(chosen) if chosen else 0
				if not chosen:
					chosen = []
		else:
			chosen = []
		x.points = "\n".join(chosen)
		x.staff_count = count

	s = _settings()
	s.enabled = 1 if data.get("enabled") else 0
	s.place_name = _text(data.get("place_name")) or "BB Academy Tuition"
	s.street_name = _text(data.get("street_name"))
	s.street_start = _text(data.get("street_start"))
	s.street_end = _text(data.get("street_end"))
	s.generate_before_minutes = min(max(cint(data.get("generate_before_minutes")), 0), 600)
	s.reach_before_minutes = min(max(cint(data.get("reach_before_minutes")), 0), 240)
	s.set(
		"slots",
		[
			{
				"slot_label": _text(x.slot_label, 60),
				"leave_time": get_time(x.leave_time).strftime("%H:%M:%S"),
				"duty_minutes": min(max(cint(x.get("duty_minutes")) or 30, 5), 240),
				"staff_count": x.staff_count,
				"points": x.points,
				"is_active": 1 if x.get("is_active", True) else 0,
			}
			for x in slots
		],
	)
	s.set(
		"posts",
		[
			{
				"post_label": _text(x.post_label, 60),
				"distance_m": min(max(cint(x.get("distance_m")), 0), 100000),
				"landmark": _text(x.get("landmark")),
				"is_gate": 1 if x.get("is_gate") else 0,
				"side": "Left" if x.get("side") == "Left" else "Right",
				"position_pct": min(max(cint(x.get("position_pct")), 0), 100),
				"is_active": 1 if x.get("is_active", True) else 0,
			}
			for x in posts
		],
	)
	s.set(
		"landmarks",
		[
			{
				"label": _text(x.label, 60),
				"kind": x.get("kind") if x.get("kind") in LANDMARK_KINDS else "Shop",
				"side": "Left" if x.get("side") == "Left" else "Right",
				"position_pct": min(max(cint(x.get("position_pct")), 0), 100),
			}
			for x in landmarks
		],
	)
	s.set("members", members)
	s.save(ignore_permissions=True)
	return get_settings()


# ---------------------------------------------------------------------------- report
def report(from_date: str | None = None, to_date: str | None = None, employee: str | None = None) -> dict:
	"""Reach report for management: every duty in the date range, the place, when the person
	reached it ("Place reached" on their phone, or marked by management) and how early or late
	that was against the timing's start."""
	_require_manage()
	today = _today()
	start_day = getdate(from_date) if from_date else today
	end_day = getdate(to_date) if to_date else start_day
	if end_day < start_day:
		start_day, end_day = end_day, start_day
	if (end_day - start_day).days >= MAX_REPORT_DAYS:
		frappe.throw(_("Pick at most {0} days.").format(MAX_REPORT_DAYS))
	cond, values = "", {"from": start_day, "to": end_day, "pt": ROSTER}
	if employee:
		cond, values["employee"] = " and a.employee = %(employee)s", employee
	rows = frappe.db.sql(
		f"""select r.name as roster, r.duty_date, r.leave_time, r.slot_label, r.duty_minutes,
			a.name as row, a.idx, a.duty_type, a.post_label, a.employee, a.employee_name, a.user,
			a.substitute_for_name, a.reached, a.reached_at, a.reached_by,
			(a.latitude is not null and a.longitude is not null and (a.latitude != 0 or a.longitude != 0)) as has_location
		from `tabDuty Roster` r join `tabDuty Assignment` a on a.parent = r.name and a.parenttype = %(pt)s
		where r.duty_date between %(from)s and %(to)s and ifnull(a.employee, '') != ''{cond}
		order by r.duty_date asc, r.leave_time asc, a.idx asc""",
		values,
		as_dict=True,
	)
	s = _settings()
	now = now_datetime()
	out, people = [], {}
	for r in rows:
		begin, _opens, closes = _window(s, r.duty_date, r.leave_time, r.duty_minutes)
		late = None
		if r.reached and r.reached_at:
			late = int((get_datetime(r.reached_at) - begin).total_seconds() // 60)
		status = "reached" if r.reached else ("missed" if now > closes else "waiting")
		out.append(
			{
				"duty_date": r.duty_date,
				"time_label": _time_label(r.leave_time),
				"slot_label": r.slot_label,
				"duty_type": r.duty_type,
				"place": r.post_label if r.duty_type == STANDING else _what(r),
				"employee": r.employee,
				"employee_name": r.employee_name,
				"substitute_for_name": r.substitute_for_name,
				"reached_at": r.reached_at if r.reached else None,
				"minutes_late": late,
				"status": status,
				"by_manager": bool(r.reached and r.reached_by and r.reached_by != r.user),
				"has_location": bool(r.has_location),
			}
		)
		p = people.setdefault(
			r.employee, {"employee": r.employee, "employee_name": r.employee_name, "duties": 0, "reached": 0, "on_time": 0, "late": 0, "missed": 0}
		)
		p["duties"] += 1
		if status == "reached":
			p["reached"] += 1
			p["late" if (late or 0) > 0 else "on_time"] += 1
		elif status == "missed":
			p["missed"] += 1
	return {
		"from_date": start_day,
		"to_date": end_day,
		"rows": out,
		"people": sorted(people.values(), key=lambda x: (x["employee_name"] or "").lower()),
	}
