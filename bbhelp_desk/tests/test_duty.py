"""Street duty: a fixed standing team per timing with points rotating by day, one-day replacements, optional rounds."""

import json
from datetime import datetime
from unittest.mock import patch

import frappe
from frappe.tests.utils import FrappeTestCase

from bbhelp_desk import permissions
from bbhelp_desk.constants import ROLE_MANAGER, ROLE_MD, ROLE_STAFF
from bbhelp_desk.services import duty
from bbhelp_desk.tests.test_permissions import as_user, make_user

DOMAIN = "bbhd.test"
TEAM = [f"dt.s{i}@{DOMAIN}" for i in range(1, 6)]
EXTRA = [f"dt.x{i}@{DOMAIN}" for i in range(1, 4)]  # not in the team: replacements / rounds
OUTSIDER, MGR, MD = f"dt.out@{DOMAIN}", f"dt.mgr@{DOMAIN}", f"dt.md@{DOMAIN}"
DAY = datetime(2026, 12, 1, 15, 30)  # 30 min before the 16:00 timing
NEXT_DAY = datetime(2026, 12, 2, 15, 30)


class TestDuty(FrappeTestCase):
	@classmethod
	def setUpClass(cls):
		cls.addClassCleanup(permissions.clear_context_cache)
		super().setUpClass()
		for u in [*TEAM, *EXTRA, OUTSIDER]:
			make_user(u, ROLE_STAFF)
		make_user(MGR, ROLE_STAFF, ROLE_MANAGER)
		make_user(MD, ROLE_STAFF, ROLE_MD)

	def setUp(self):
		permissions.clear_context_cache()
		frappe.db.savepoint("bbhd_dt")
		free = frappe.get_all("Employee", filters={"user_id": ["is", "not set"]}, pluck="name", limit=8)
		self.assertEqual(len(free), 8, "needs 8 employees without a user")
		self.emp = {}
		for user, emp in zip([*TEAM, *EXTRA], free):
			frappe.db.set_value("Employee", emp, {"user_id": user, "status": "Active"})
			self.emp[user] = emp
		self.e = [self.emp[u] for u in TEAM]
		self.x = [self.emp[u] for u in EXTRA]
		s = frappe.get_doc("Duty Settings")
		s.enabled, s.street_name, s.generate_before_minutes, s.reach_before_minutes = 1, "Test Street", 60, 20
		s.set("slots", [
			{"slot_label": "T1", "leave_time": "16:00:00", "duty_minutes": 30, "is_active": 1},
			{"slot_label": "T2", "leave_time": "17:00:00", "duty_minutes": 30, "is_active": 1},
		])
		s.set("posts", [{"post_label": f"P{i}", "is_gate": int(i == 2), "is_active": 1} for i in range(5)])
		# both timings start with the same team; test_each_timing_has_its_own_team changes that
		s.set("members", [{"leave_time": t, "employee": e, "is_active": 1} for t in ("16:00:00", "17:00:00") for e in self.e])
		s.save(ignore_permissions=True)
		for name in frappe.get_all("Duty Roster", filters={"duty_date": ["in", [DAY.date(), NEXT_DAY.date()]]}, pluck="name"):
			frappe.db.delete("Duty Assignment", {"parent": name})
			frappe.db.delete("Duty Roster", name)
		frappe.db.delete("Duty Substitute", {"duty_date": ["in", [DAY.date(), NEXT_DAY.date()]]})
		frappe.db.delete("Duty Round Plan", {"duty_date": ["in", [DAY.date(), NEXT_DAY.date()]]})
		self.present = set(self.emp.values())

	def tearDown(self):
		frappe.db.rollback(save_point="bbhd_dt")
		frappe.set_user("Administrator")
		permissions.clear_context_cache()

	def run_at(self, when, fn, *args, user="Administrator"):
		with patch.object(duty, "now_datetime", return_value=when), patch.object(
			duty, "present_employees", side_effect=lambda day, emps: self.present & set(emps)
		):
			return as_user(user, fn, *args)

	def roster(self, hhmm="1600", when=DAY):
		return frappe.get_doc("Duty Roster", f"DUTY-{when.date()}-{hhmm}")

	@staticmethod
	def rot(members, when=DAY):
		"""The team's order on ``when``: one place on every day."""
		k = when.date().toordinal() % len(members)
		return members[k:] + members[:k]

	def standing(self, doc):
		return [(r.employee, r.substitute_for) for r in doc.assignments if r.duty_type == "Standing"]

	def rounds(self, doc):
		return [(r.duty_type, r.employee) for r in doc.assignments if r.duty_type != "Standing"]

	# ------------------------------------------------------------------ access
	def test_only_duty_people_and_management_see_duty(self):
		self.assertTrue(duty.access(TEAM[0])["member"])
		self.assertFalse(duty.access(OUTSIDER)["member"])
		self.assertTrue(duty.access(MGR)["manage"] and duty.access(MD)["manage"])
		with self.assertRaises(frappe.PermissionError):
			self.run_at(DAY, duty.view, user=OUTSIDER)
		self.run_at(DAY, duty.view, user=TEAM[0])
		for fn, args in ((duty.get_settings, ()), (duty.save_settings, ({},)), (duty.people, ()), (duty.set_rounds, ("x",))):
			with self.assertRaises(frappe.PermissionError):
				self.run_at(DAY, fn, *args, user=TEAM[0])
		self.assertFalse(frappe.has_permission("Duty Roster", "read", user=MGR))
		self.assertFalse(frappe.has_permission("Duty Substitute", "read", user=MGR))

	# ------------------------------------------------------------------ allocation
	def test_whole_team_stands_and_positions_rotate(self):
		self.present.discard(self.e[1])  # absent members are still allocated, shown absent
		self.run_at(DAY, duty.ensure_rosters)
		self.assertFalse(frappe.db.exists("Duty Roster", f"DUTY-{DAY.date()}-1700"), "17:00 is not due yet")
		e = self.e
		self.assertEqual(self.standing(self.roster()), [(x, None) for x in self.rot(e)])

		self.run_at(datetime(2026, 12, 1, 16, 15), duty.ensure_rosters)
		self.assertEqual(self.standing(self.roster("1700")), [(x, None) for x in self.rot(e)])
		# the next day the team moves on by one point
		self.run_at(NEXT_DAY, duty.ensure_rosters)
		self.assertEqual(self.standing(self.roster(when=NEXT_DAY)), [(x, None) for x in self.rot(e, NEXT_DAY)])
		self.assertEqual(self.rot(e, NEXT_DAY), self.rot(e)[1:] + self.rot(e)[:1])
		# running again never makes a second list
		self.run_at(datetime(2026, 12, 1, 16, 20), duty.ensure_rosters)
		self.assertEqual(frappe.db.count("Duty Roster", {"duty_date": DAY.date()}), 2)

		v = self.run_at(DAY, duty.view, None, "16:00", user=MGR)
		absent = [r for r in v["roster"]["rows"] if not r["present"]]
		self.assertEqual([r["employee"] for r in absent], [e[1]])
		self.assertEqual(v["roster"]["counts"]["absent_standing"], 1)
		# checks in late: no longer absent, nothing to change by hand
		self.present.add(e[1])
		v = self.run_at(DAY, duty.view, None, "16:00", user=MGR)
		self.assertTrue(all(r["present"] for r in v["roster"]["rows"]))

	def test_replacement_is_for_the_day_only(self):
		e, x = self.e, self.x
		self.present.discard(e[2])
		self.run_at(DAY, duty.ensure_rosters)
		out = self.run_at(DAY, duty.replace_for_day, None, e[2], x[0], user=MGR)
		self.assertEqual(out["timings_updated"], 1)
		self.assertIn((x[0], e[2]), self.standing(self.roster()))
		# later timings that day use the replacement too
		self.run_at(datetime(2026, 12, 1, 16, 15), duty.ensure_rosters)
		t2 = self.standing(self.roster("1700"))
		self.assertIn((x[0], e[2]), t2)
		self.assertNotIn(e[2], [a for a, _b in t2])

		# a team member cannot be the replacement, nor can one person replace two members
		with self.assertRaises(frappe.ValidationError):
			self.run_at(DAY, duty.replace_for_day, None, e[3], e[4], user=MGR)
		with self.assertRaises(frappe.ValidationError):
			self.run_at(DAY, duty.replace_for_day, None, e[3], x[0], user=MGR)

		# the next day the configured member is back
		self.run_at(NEXT_DAY, duty.ensure_rosters)
		self.assertIn(e[2], [a for a, _b in self.standing(self.roster(when=NEXT_DAY))])
		self.assertNotIn(x[0], [a for a, _b in self.standing(self.roster(when=NEXT_DAY))])

		# bringing them back the same day restores the open timings
		self.run_at(datetime(2026, 12, 1, 16, 15), duty.replace_for_day, "2026-12-01", e[2], None, user=MGR)
		self.assertIn((e[2], None), self.standing(self.roster("1700")))
		# 16:00 is still open at 16:15 too
		self.assertIn((e[2], None), self.standing(self.roster()))
		self.assertFalse(frappe.db.exists("Duty Substitute", {"duty_date": DAY.date()}))

	def test_rounds_are_optional_and_checked(self):
		e, x = self.e, self.x
		self.run_at(DAY, duty.ensure_rosters)
		t1 = self.roster().name
		self.assertEqual(self.rounds(self.roster()), [])
		with self.assertRaises(frappe.ValidationError):
			self.run_at(DAY, duty.set_rounds, t1, x[0], None, user=MGR)  # rider without pillion
		with self.assertRaises(frappe.ValidationError):
			self.run_at(DAY, duty.set_rounds, t1, x[0], e[0], user=MGR)  # pillion is standing
		with self.assertRaises(frappe.ValidationError):
			self.run_at(DAY, duty.set_rounds, t1, x[0], x[1], [x[1]], user=MGR)  # same person twice
		self.run_at(DAY, duty.set_rounds, t1, x[0], x[1], [x[2]], user=MGR)
		self.assertEqual(self.rounds(self.roster()), [("Bike Rider", x[0]), ("Pillion", x[1]), ("Walking", x[2])])

		# round staff confirm their own duty; changing the walking round keeps the bike pair's "reached"
		at = datetime(2026, 12, 1, 15, 45)
		rider = next(r for r in self.roster().assignments if r.duty_type == "Bike Rider")
		self.run_at(at, duty.mark_reached, t1, rider.name, user=EXTRA[0])
		self.run_at(at, duty.set_rounds, t1, x[0], x[1], "[]", user=MGR)
		doc = self.roster()
		self.assertEqual(self.rounds(doc), [("Bike Rider", x[0]), ("Pillion", x[1])])
		self.assertTrue(next(r for r in doc.assignments if r.duty_type == "Bike Rider").reached)
		# real rounds on later days would win: hide them (rolled back with the test)
		frappe.db.delete("Duty Assignment", {"parenttype": "Duty Roster", "parent": [">", t1], "duty_type": ["in", duty.ROUND_TYPES]})
		self.assertEqual(self.run_at(DAY, duty.last_rounds)["bike_rider"], x[0])
		mine = self.run_at(at, duty.view, user=EXTRA[1])["mine"]
		self.assertEqual(mine[0]["duty_type"], "Pillion")
		# removing both rounds
		self.run_at(at, duty.set_rounds, t1, None, None, None, user=MGR)
		self.assertEqual(self.rounds(self.roster()), [])
		# over: no more changes
		with self.assertRaises(frappe.ValidationError):
			self.run_at(datetime(2026, 12, 1, 16, 31), duty.set_rounds, t1, x[0], x[1], user=MGR)

	def test_rounds_planned_ahead_only_when_needed(self):
		e, x = self.e, self.x
		day2 = str(NEXT_DAY.date())
		with self.assertRaises(frappe.PermissionError):
			self.run_at(DAY, duty.plan_rounds, day2, ["16:00"], x[0], x[1], user=TEAM[0])
		with self.assertRaises(frappe.ValidationError):
			self.run_at(NEXT_DAY, duty.plan_rounds, str(DAY.date()), ["16:00"], x[0], x[1], user=MGR)  # past day
		with self.assertRaises(frappe.ValidationError):
			self.run_at(DAY, duty.plan_rounds, day2, ["16:00"], x[0], e[0], user=MGR)  # team stands all day
		with self.assertRaises(frappe.ValidationError):
			self.run_at(DAY, duty.plan_rounds, day2, [], x[0], x[1], user=MGR)  # no timing

		# tomorrow, both timings, before any list exists
		r = self.run_at(DAY, duty.plan_rounds, day2, ["16:00", "17:00"], x[0], x[1], [x[2]], user=MGR)
		self.assertEqual((r["planned"], r["lists_updated"]), (2, 0))
		self.assertTrue(self.run_at(DAY, duty.access, EXTRA[0])["member"], "a planned rider can open the duty screen")
		mine = self.run_at(DAY, duty.view, user=EXTRA[0])["planned"]
		self.assertEqual([(m["time_label"], m["duty_type"]) for m in mine], [("4:00 PM", "Bike Rider"), ("5:00 PM", "Bike Rider")])
		v = self.run_at(DAY, duty.view, day2, user=MGR)
		self.assertTrue(all(sl["rounds_planned"] and sl["rounds"]["bike_rider"] == x[0] for sl in v["slots"]))

		# nothing planned for today: today's lists have no rounds
		self.run_at(DAY, duty.ensure_rosters)
		self.assertEqual(self.rounds(self.roster()), [])
		# tomorrow the lists are made with the planned rounds
		self.run_at(NEXT_DAY, duty.ensure_rosters)
		want = [("Bike Rider", x[0]), ("Pillion", x[1]), ("Walking", x[2])]
		self.assertEqual(self.rounds(self.roster(when=NEXT_DAY)), want)
		self.run_at(datetime(2026, 12, 2, 16, 15), duty.ensure_rosters)
		self.assertEqual(self.rounds(self.roster("1700", NEXT_DAY)), want)

		# a timing whose list exists is changed directly; empty values remove the rounds
		r = self.run_at(datetime(2026, 12, 2, 16, 20), duty.plan_rounds, day2, ["16:00", "17:00"], None, None, [], user=MGR)
		self.assertEqual(r["lists_updated"], 2)
		self.assertEqual(self.rounds(self.roster("1700", NEXT_DAY)), [])
		with self.assertRaises(frappe.ValidationError):  # 16:00 is over by 16:31
			self.run_at(datetime(2026, 12, 2, 16, 31), duty.plan_rounds, day2, ["16:00"], x[0], x[1], user=MGR)

	def test_planned_round_person_who_ends_up_standing_is_left_out(self):
		x = self.x
		day2 = str(NEXT_DAY.date())
		self.run_at(DAY, duty.plan_rounds, day2, ["16:00"], None, None, [x[0], x[1]], user=MGR)
		# planned to walk, then made the replacement for an absent member that day
		self.run_at(DAY, duty.replace_for_day, day2, self.e[0], x[0], user=MGR)
		self.run_at(NEXT_DAY, duty.ensure_rosters)
		self.assertEqual(self.rounds(self.roster(when=NEXT_DAY)), [("Walking", x[1])])

	def test_confirm_window_swap_and_locations(self):
		self.run_at(DAY, duty.ensure_rosters)
		t1 = self.roster()
		mine = next(r for r in t1.assignments if r.user == TEAM[0])
		other = next(r for r in t1.assignments if r.employee and r.user != TEAM[0])
		with self.assertRaises(frappe.ValidationError):
			self.run_at(DAY, duty.mark_reached, t1.name, mine.name, user=TEAM[0])  # opens 15:40
		at = datetime(2026, 12, 1, 15, 45)
		self.run_at(at, duty.mark_reached, t1.name, mine.name, "13.05", "80.25", "12", user=TEAM[0])
		self.assertTrue(next(r for r in self.roster().assignments if r.name == mine.name).latitude == 13.05)
		with self.assertRaises(frappe.PermissionError):
			self.run_at(at, duty.mark_reached, t1.name, other.name, user=TEAM[0])
		with self.assertRaises(frappe.ValidationError):
			self.run_at(datetime(2026, 12, 1, 16, 31), duty.mark_reached, t1.name, other.name, user=other.user)

		v = self.run_at(at, duty.view, user=other.user)
		self.assertTrue(all("location" not in r for r in v["roster"]["rows"]))
		self.assertNotIn("team", v)
		self.assertIn("location", next(r for r in self.run_at(at, duty.view, user=MD)["roster"]["rows"] if r["row"] == mine.name))

		# swapping two points moves the people and resets "reached"
		self.run_at(at, duty.swap, t1.name, mine.name, other.name, user=MGR)
		rows = {r.name: r for r in self.roster().assignments}
		self.assertEqual(rows[other.name].employee, mine.employee)
		self.assertEqual(rows[mine.name].employee, other.employee)
		self.assertFalse(rows[other.name].reached)

	def test_each_timing_has_its_own_team(self):
		e, x = self.e, self.x
		t2 = [x[0], x[1], e[0]]
		s = frappe.get_doc("Duty Settings")
		s.set(
			"members",
			[{"leave_time": "16:00:00", "employee": m, "is_active": 1} for m in e[:4]]
			+ [{"leave_time": "17:00:00", "employee": m, "is_active": 1} for m in t2],
		)
		s.save(ignore_permissions=True)
		self.run_at(datetime(2026, 12, 1, 16, 15), duty.ensure_rosters)
		self.assertEqual([a for a, _b in self.standing(self.roster())][:4], self.rot(e[:4]))
		self.assertEqual([a for a, _b in self.standing(self.roster("1700"))][:3], self.rot(t2))
		self.assertEqual([a for a, _b in self.standing(self.roster("1700"))][3:], [None, None])
		# e[4] is in no timing any more; x[0] (17:00 only) sees the screen
		self.assertFalse(duty.access(TEAM[4])["member"])
		self.assertTrue(duty.access(EXTRA[0])["member"])
		# x[2] replaces e[0] (in both timings) in both; x[0] cannot replace e[0]: same 17:00 team
		with self.assertRaises(frappe.ValidationError):
			self.run_at(datetime(2026, 12, 1, 16, 15), duty.replace_for_day, None, e[0], x[0], user=MGR)
		# x[0] may replace e[1] (16:00 only) although x[0] stands at 17:00
		out = self.run_at(datetime(2026, 12, 1, 16, 15), duty.replace_for_day, None, e[1], x[0], user=MGR)
		self.assertEqual(out["timings_updated"], 1)
		self.assertIn((x[0], e[1]), self.standing(self.roster()))
		# a timing with no team gets no list
		s = frappe.get_doc("Duty Settings")
		s.set("members", [m for m in s.members if duty._key(m.leave_time) == "16:00"])
		s.save(ignore_permissions=True)
		self.run_at(datetime(2026, 12, 2, 16, 15), duty.ensure_rosters)
		self.assertTrue(frappe.db.exists("Duty Roster", f"DUTY-{NEXT_DAY.date()}-1600"))
		self.assertFalse(frappe.db.exists("Duty Roster", f"DUTY-{NEXT_DAY.date()}-1700"))
		with self.assertRaises(frappe.ValidationError):
			self.run_at(datetime(2026, 12, 2, 16, 15), duty.allocate_now, "17:00", user=MGR)

	def test_reallocate_uses_the_current_team_and_keeps_rounds(self):
		e, x = self.e, self.x
		self.run_at(DAY, duty.ensure_rosters)
		self.run_at(DAY, duty.set_rounds, self.roster().name, x[0], x[1], user=MGR)
		# the team changes before the timing: make the list again
		s = frappe.get_doc("Duty Settings")
		new = [e[4], e[0], e[1], e[2], x[2]]
		s.set("members", [{"leave_time": "16:00:00", "employee": m, "is_active": 1} for m in new])
		s.save(ignore_permissions=True)
		self.run_at(DAY, duty.reallocate, self.roster().name, user=MGR)
		doc = self.roster()
		self.assertEqual([a for a, _b in self.standing(doc)], self.rot(new))
		self.assertEqual(self.rounds(doc), [("Bike Rider", x[0]), ("Pillion", x[1])])

	def test_settings_round_trip(self):
		data = self.run_at(DAY, duty.get_settings, user=MGR)
		slot = data["slots"][0]
		self.assertEqual(len(slot["today_positions"]), 5)
		self.assertEqual({m["employee"] for m in slot["members"]}, set(self.e))
		data["posts"].append({"post_label": "P9", "is_active": False})  # 6 active points would need a choice of 5
		data["street_start"], data["street_end"] = "North Rd", "South Rd"
		data["posts"][0].update(side="Left", position_pct=140)
		data["landmarks"] = [{"label": "Juice shop", "kind": "Shop", "side": "Left", "position_pct": 90}]
		out = self.run_at(DAY, duty.save_settings, data, user=MGR)
		self.assertEqual(out["posts"][-1]["post_label"], "P9")
		self.assertEqual((out["street_start"], out["street_end"]), ("North Rd", "South Rd"))
		self.assertEqual((out["posts"][0]["side"], out["posts"][0]["position_pct"]), ("Left", 100))
		self.assertEqual(out["landmarks"], [{"label": "Juice shop", "kind": "Shop", "side": "Left", "position_pct": 90}])
		self.assertEqual(self.run_at(DAY, duty.view, user=MGR)["landmarks"][0]["label"], "Juice shop")
		self.assertEqual([len(x["members"]) for x in out["slots"]], [5, 5])
		# moving a timing's start time keeps its team
		data["slots"][1]["leave_time"] = "17:30"
		data["slots"][1]["members"] = data["slots"][1]["members"][:2]
		out = self.run_at(DAY, duty.save_settings, data, user=MGR)
		self.assertEqual((out["slots"][1]["leave_time"], len(out["slots"][1]["members"])), ("17:30", 2))
		data["posts"][0]["is_gate"] = True
		with self.assertRaises(frappe.ValidationError):
			self.run_at(DAY, duty.save_settings, data, user=MGR)  # two gates
		data["posts"][0]["is_gate"] = False
		data["slots"][0]["members"].append(data["slots"][0]["members"][0])
		with self.assertRaises(frappe.ValidationError):
			self.run_at(DAY, duty.save_settings, data, user=MGR)

	# ------------------------------------------------------------------ gate, staff count, report
	def set_team(self, members, gate=None, **slot):
		s = frappe.get_doc("Duty Settings")
		s.set(
			"members",
			[{"leave_time": "16:00:00", "employee": m, "at_gate": int(m == gate), "is_active": 1} for m in members],
		)
		for k, v in slot.items():
			s.slots[0].set(k, v)
		s.save(ignore_permissions=True)

	def test_gate_member_is_fixed_and_others_rotate(self):
		e = self.e
		self.set_team(e, gate=e[3])
		for when in (DAY, NEXT_DAY):
			self.run_at(when, duty.ensure_rosters)
			rows = self.standing(self.roster(when=when))
			self.assertEqual(rows[2], (e[3], None), "P2 is the gate")
			others = [e[0], e[1], e[2], e[4]]
			self.assertEqual([a for a, _b in rows[:2] + rows[3:]], self.rot(others, when))
		# an absent gate member's replacement takes the gate
		self.run_at(datetime(2026, 12, 2, 15, 35), duty.replace_for_day, None, e[3], self.x[0], user=MGR)
		self.assertEqual(self.standing(self.roster(when=NEXT_DAY))[2], (self.x[0], e[3]))

	def test_staff_count_and_points(self):
		e = self.e
		self.set_team(e, gate=e[0], staff_count=2, points="P2\nP4")
		self.run_at(DAY, duty.ensure_rosters)
		doc = self.roster()
		self.assertEqual([r.post_label for r in doc.assignments], ["P2", "P4"])
		self.assertEqual(self.standing(doc)[0], (e[0], None))
		# by hand: count and points are asked; more than 5 or a wrong number of points is refused
		self.run_at(DAY, duty.reallocate, doc.name, 3, '["P0","P2","P3"]', user=MGR)
		self.assertEqual([r.post_label for r in self.roster().assignments], ["P0", "P2", "P3"])
		with self.assertRaises(frappe.ValidationError):
			self.run_at(DAY, duty.reallocate, doc.name, 2, '["P0"]', user=MGR)
		with self.assertRaises(frappe.ValidationError):
			self.run_at(DAY, duty.reallocate, doc.name, 6, "", user=MGR)
		# settings: 2 staff need 2 points
		data = self.run_at(DAY, duty.get_settings, user=MGR)
		self.assertEqual((data["slots"][0]["staff_count"], data["slots"][0]["points"]), (2, ["P2", "P4"]))
		data["slots"][0]["points"] = ["P1"]  # a place gone: the count follows what is left
		out = self.run_at(DAY, duty.save_settings, data, user=MGR)
		self.assertEqual((out["slots"][0]["staff_count"], out["slots"][0]["points"]), (1, ["P1"]))
		data["slots"][0]["points"] = ["P1", "P3"]
		data["slots"][0]["members"][1]["at_gate"] = True
		with self.assertRaises(frappe.ValidationError):  # two at the gate
			self.run_at(DAY, duty.save_settings, data, user=MGR)

	def test_reach_report(self):
		self.run_at(DAY, duty.ensure_rosters)
		t1 = self.roster()
		mine = next(r for r in t1.assignments if r.user == TEAM[0])
		out = self.run_at(datetime(2026, 12, 1, 15, 55), duty.mark_reached, t1.name, mine.name, user=TEAM[0])
		self.assertEqual(out["place"], mine.post_label)
		late = next(r for r in t1.assignments if r.user == TEAM[1])
		self.run_at(datetime(2026, 12, 1, 16, 7), duty.set_reached, t1.name, late.name, 1, user=MGR)
		with self.assertRaises(frappe.PermissionError):
			self.run_at(DAY, duty.report, "2026-12-01", user=TEAM[0])
		rep = self.run_at(datetime(2026, 12, 1, 17, 0), duty.report, "2026-12-01", "2026-12-01", user=MGR)
		rows = {r["employee"]: r for r in rep["rows"] if r["slot_label"] == "T1"}
		self.assertEqual((rows[self.e[0]]["minutes_late"], rows[self.e[0]]["place"]), (-5, mine.post_label))
		self.assertEqual((rows[self.e[1]]["minutes_late"], rows[self.e[1]]["by_manager"]), (7, True))
		self.assertEqual(rows[self.e[2]]["status"], "missed")
		p0 = next(p for p in rep["people"] if p["employee"] == self.e[0])
		self.assertEqual((p0["on_time"], p0["late"]), (1, 0))

	def test_set_count_before_the_list(self):
		with self.assertRaises(frappe.PermissionError):
			self.run_at(DAY, duty.set_slot_staff, "16:00", 2, '["P1","P2"]', user=TEAM[0])
		with self.assertRaises(frappe.ValidationError):
			self.run_at(DAY, duty.set_slot_staff, "16:00", 2, '["P1"]', user=MGR)
		self.run_at(DAY, duty.set_slot_staff, "16:00", 2, '["P1","P2"]', user=MGR)
		v = self.run_at(datetime(2026, 12, 1, 14, 0), duty.view, None, "16:00", user=MGR)
		slot = next(x for x in v["slots"] if x["key"] == "16:00")
		self.assertEqual((slot["default_points"], slot["team_size"], slot["roster"]), (["P1", "P2"], 5, None))
		self.run_at(DAY, duty.ensure_rosters)
		self.assertEqual([r.post_label for r in self.roster().assignments], ["P1", "P2"])

	def test_add_staff_for_one_timing_from_the_duty_screen(self):
		e, x = self.e, self.x
		places = [{"post_label": "P2", "employee": x[0]}, {"post_label": "P0", "employee": e[1]}, {"post_label": "P4", "employee": e[2]}]
		with self.assertRaises(frappe.PermissionError):
			self.run_at(DAY, duty.staff_timing, "16:00", places, user=TEAM[0])
		with self.assertRaises(frappe.ValidationError):  # same person twice
			self.run_at(DAY, duty.staff_timing, "16:00", [*places, {"post_label": "P1", "employee": e[1]}], user=MGR)
		with self.assertRaises(frappe.ValidationError):  # more than 5
			self.run_at(DAY, duty.staff_timing, "16:00", [{"post_label": f"P{i}", "employee": m} for i, m in enumerate([*e, x[1]])], user=MGR)
		out = self.run_at(DAY, duty.staff_timing, "16:00", json.dumps(places), user=MGR)
		self.assertTrue(out["allocated"])
		# today's list is exactly as chosen, in street order; the gate person is fixed
		self.assertEqual([(r.post_label, r.employee) for r in self.roster().assignments], [("P0", e[1]), ("P2", x[0]), ("P4", e[2])])
		s = frappe.get_doc("Duty Settings")
		self.assertEqual(duty.gate_member(s, "16:00"), x[0])
		self.assertEqual(set(duty.team(s, "17:00")), set(e), "other timings keep their team")
		# changing it again remakes today's list
		places[1]["employee"] = e[3]
		self.run_at(DAY, duty.staff_timing, "16:00", places, user=MGR)
		self.assertEqual([r.employee for r in self.roster().assignments], [e[3], x[0], e[2]])
		# tomorrow: gate stays, the others move on
		self.run_at(NEXT_DAY, duty.ensure_rosters)
		rows = [(r.post_label, r.employee) for r in self.roster(when=NEXT_DAY).assignments]
		self.assertEqual(rows[1], ("P2", x[0]))
		self.assertEqual({rows[0][1], rows[2][1]}, {e[3], e[2]})
		self.assertNotEqual(rows[0][1], e[3])

	def test_add_staff_after_the_timing_is_over_is_for_tomorrow(self):
		e, x = self.e, self.x
		places = [{"post_label": "P0", "employee": e[4]}, {"post_label": "P2", "employee": x[1]}, {"post_label": "P3", "employee": e[0]}]
		out = self.run_at(datetime(2026, 12, 1, 16, 45), duty.staff_timing, "16:00", places, user=MGR)
		self.assertFalse(out["allocated"])
		self.assertIn("tomorrow", out["note"])
		self.assertFalse(frappe.db.exists("Duty Roster", f"DUTY-{DAY.date()}-1600"))
		# tomorrow's list is exactly as chosen
		self.run_at(NEXT_DAY, duty.ensure_rosters)
		self.assertEqual([(r.post_label, r.employee) for r in self.roster(when=NEXT_DAY).assignments], [("P0", e[4]), ("P2", x[1]), ("P3", e[0])])
