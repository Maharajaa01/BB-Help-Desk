"""Satisfaction analytics over Helpdesk Feedback.

* Average score = sum of valid ratings / number of valid ratings (1-5; responses without a
  rating are left out, never counted as negative).
* Satisfaction % = ratings of 4 or 5 / valid ratings x 100.
* Management only, and only over issues the viewer may manage: MD Only issues are counted for
  the MD alone (``permissions.issue_condition(..., management_only=True)``).
* Manager performance shows workload and timings next to satisfaction, listed by name, never
  ranked by score.
"""

import frappe
from frappe import _
from frappe.utils import add_months, cint, flt, get_first_day, getdate

from bbhelp_desk import permissions
from bbhelp_desk.constants import ISSUE
from bbhelp_desk.services.suggestions import require_helpdesk_user
from bbhelp_desk.utils import full_name

LABELS = {1: "Very Dissatisfied", 2: "Dissatisfied", 3: "Neutral", 4: "Satisfied", 5: "Very Satisfied"}


def _require_management():
	require_helpdesk_user()
	if not permissions.is_management():
		frappe.throw(_("Only the management team can see satisfaction analytics."), frappe.PermissionError)


def _scope(department=None, date_from=None, date_to=None, manager=None):
	"""SQL over `tabHelpdesk Feedback` f joined to the permitted issues i."""
	cond = permissions.issue_condition(frappe.session.user, management_only=True)
	cond = cond.replace("`tabHelpdesk Issue`", "i") if cond else "1=1"
	parts, params = [cond], {}
	if department:
		parts.append("i.department = %(department)s")
		params["department"] = department
	if date_from:
		parts.append("f.submitted_on >= %(date_from)s")
		params["date_from"] = getdate(date_from)
	if date_to:
		parts.append("f.submitted_on < date_add(%(date_to)s, interval 1 day)")
		params["date_to"] = getdate(date_to)
	if manager:
		parts.append("f.manager = %(manager)s")
		params["manager"] = manager
	return " and ".join(parts), params


FROM = "from `tabHelpdesk Feedback` f join `tabHelpdesk Issue` i on i.name = f.issue"


def _summary(rows) -> dict:
	# SQL SUM() over zero rows is NULL: treat as 0
	n = sum(cint(r["n"]) for r in rows)
	rated = sum(cint(r["rated"]) for r in rows)
	total = sum(flt(r["score_sum"]) for r in rows)
	positive = sum(cint(r["positive"]) for r in rows)
	return {
		"responses": n,
		"rated": rated,
		"average": round(total / rated, 2) if rated else None,
		"satisfaction_percent": round(positive * 100 / rated, 1) if rated else None,
		"positive": positive,
	}


AGG = """count(*) n, sum(ifnull(f.score, 0) > 0) rated, sum(ifnull(f.score, 0)) score_sum,
	sum(f.score >= 4) positive, sum(f.score <= 2 and f.score > 0) negative"""


def dashboard(department=None, date_from=None, date_to=None) -> dict:
	_require_management()
	where, params = _scope(department, date_from, date_to)
	q = lambda sql, extra=None: frappe.db.sql(sql, {**params, **(extra or {})}, as_dict=True)  # noqa: E731

	overall = q(f"select {AGG} {FROM} where {where}")[0]
	dist = {r.score: r.n for r in q(f"select f.score, count(*) n {FROM} where {where} and f.score > 0 group by f.score")}
	distribution = []
	rated = sum(dist.values())
	for s in range(1, 6):
		distribution.append(
			{"score": s, "label": LABELS[s], "n": cint(dist.get(s)), "percent": round(cint(dist.get(s)) * 100 / rated, 1) if rated else 0}
		)
	verdicts = {r.verdict: r.n for r in q(f"select f.verdict, count(*) n {FROM} where {where} group by f.verdict")}
	solved = {r.problem_solved: r.n for r in q(f"select f.problem_solved, count(*) n {FROM} where {where} and ifnull(f.problem_solved, '') != '' group by f.problem_solved")}

	by_department = [
		{"label": r.label, **_summary([r])}
		for r in q(f"select ifnull(i.department, 'Not set') label, {AGG} {FROM} where {where} group by i.department order by n desc limit 15")
	]
	by_manager = [
		{"label": full_name(r.manager) or _("Not assigned"), "user": r.manager, **_summary([r])}
		for r in q(f"select f.manager, {AGG} {FROM} where {where} group by f.manager")
	]
	by_manager.sort(key=lambda r: (r["label"] or "").lower())

	since = get_first_day(add_months(getdate(), -11))
	months = {
		r.ym: r
		for r in q(
			f"select date_format(f.submitted_on, '%%Y-%%m') ym, {AGG} {FROM} where {where} and f.submitted_on >= %(since)s group by ym",
			{"since": since},
		)
	}
	monthly = []
	for i in range(12):
		ym = add_months(since, i).strftime("%Y-%m")
		r = months.get(ym)
		monthly.append({"month": ym, **(_summary([r]) if r else _summary([]))})

	icond = permissions.issue_condition(frappe.session.user, management_only=True) or "1=1"
	iparams, iparts = {}, [icond]
	if department:
		iparts.append("`tabHelpdesk Issue`.department = %(department)s")
		iparams["department"] = department
	reopened = frappe.db.sql(
		f"select count(*) from `tabHelpdesk Issue` where {' and '.join(iparts)} and reopen_count > 0", iparams
	)[0][0]

	s = _summary([overall])
	return {
		**s,
		"very_satisfied": cint(dist.get(5)),
		"dissatisfied": cint(dist.get(1)) + cint(dist.get(2)),
		"solution_ok": cint(verdicts.get("Solution OK")),
		"solution_not_ok": cint(verdicts.get("Solution Not OK")),
		"problem_solved": {k: cint(solved.get(k)) for k in ("Yes", "Partially", "No")},
		"reopened_issues": reopened,
		"distribution": distribution,
		"by_department": by_department,
		"by_manager": by_manager,
		"monthly": monthly,
	}


def manager_performance(department=None, date_from=None, date_to=None) -> list[dict]:
	"""Workload, timings and satisfaction per person who handled issues (alphabetical)."""
	_require_management()
	icond = permissions.issue_condition(frappe.session.user, management_only=True) or "1=1"
	icond = icond.replace("`tabHelpdesk Issue`", "i")
	parts, params = [icond, "ifnull(i.assigned_to, '') != ''"], {}
	if department:
		parts.append("i.department = %(department)s")
		params["department"] = department
	if date_from:
		parts.append("i.creation >= %(date_from)s")
		params["date_from"] = getdate(date_from)
	if date_to:
		parts.append("i.creation < date_add(%(date_to)s, interval 1 day)")
		params["date_to"] = getdate(date_to)
	where = " and ".join(parts)
	issues = frappe.db.sql(
		f"""select i.assigned_to user, count(*) handled, sum(i.status = 'Resolved') resolved,
			avg(i.first_response_time) avg_first_response, avg(case when i.status = 'Resolved' then i.resolution_time end) avg_resolution,
			sum(i.reopen_count > 0) reopened
		from `tabHelpdesk Issue` i where {where} group by i.assigned_to""",
		params,
		as_dict=True,
	)
	fwhere, fparams = _scope(department, date_from, date_to)
	fb = {
		r.manager: r
		for r in frappe.db.sql(f"select f.manager, {AGG} {FROM} where {fwhere} group by f.manager", fparams, as_dict=True)
	}
	out = []
	for r in issues:
		f = fb.get(r.user)
		s = _summary([f]) if f else _summary([])
		out.append(
			{
				"user": r.user,
				"name": full_name(r.user),
				"handled": cint(r.handled),
				"resolved": cint(r.resolved),
				"avg_first_response": flt(r.avg_first_response) or None,
				"avg_resolution": flt(r.avg_resolution) or None,
				"reopened": cint(r.reopened),
				"responses": s["responses"],
				"average": s["average"],
				"satisfaction_percent": s["satisfaction_percent"],
				"positive": s["positive"],
			}
		)
	out.sort(key=lambda r: (r["name"] or "").lower())
	return out


def my_feedback() -> dict:
	"""The signed-in person's feedback responses, and solutions waiting for their response."""
	require_helpdesk_user()
	user = frappe.session.user
	rows = frappe.db.sql(
		"""select f.issue, i.subject, f.cycle, f.verdict, f.score, f.problem_solved, f.feedback, f.submitted_on
		from `tabHelpdesk Feedback` f join `tabHelpdesk Issue` i on i.name = f.issue
		where f.submitted_by = %(me)s and i.raised_by = %(me)s order by f.submitted_on desc limit 100""",
		{"me": user},
		as_dict=True,
	)
	waiting = frappe.get_all(
		ISSUE,
		filters={"raised_by": user, "status": "Solution Submitted"},
		fields=["name", "subject", "solution_submitted_at", "assigned_to_name"],
		order_by="solution_submitted_at desc",
	)
	return {"rows": rows, "waiting": waiting}
