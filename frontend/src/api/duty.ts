import { time12 } from "@/lib/format"

import { call } from "./client"

const post = <T>(name: string, args: Record<string, unknown>) => call<T>(name, args, { method: "POST" })

export type DutyType = "Standing" | "Bike Rider" | "Pillion" | "Walking"
export type DutyPhase = "upcoming" | "open" | "over"

export interface DutyCounts {
	total: number
	filled: number
	vacant: number
	reached: number
	absent: number
	standing: number
	absent_standing: number
	bike: number
	walking: number
}

export interface DutyRow {
	row: string
	duty_type: DutyType
	post_label: string
	distance_m: number | null
	employee: string | null
	employee_name: string | null
	user: string | null
	photo: string | null
	/** has a submitted Present attendance that day */
	present: boolean
	/** the absent team member this person is replacing for the day */
	substitute_for: string | null
	substitute_for_name: string | null
	manual: boolean
	reached: boolean
	reached_at: string | null
	mine: boolean
	has_location: boolean
	/** management only */
	location?: { lat: number; lng: number; accuracy_m: number | null }
}

export interface DutyRoster {
	name: string
	duty_date: string
	leave_time: string
	time_label: string
	end_label: string
	slot_label: string
	duty_minutes: number
	opens_at: string
	closes_at: string
	phase: DutyPhase
	generated_at: string
	counts: DutyCounts
	rows: DutyRow[]
}

export interface DutySlot {
	key: string
	time_label: string
	end_label: string
	slot_label: string
	roster: string | null
	allocate_at: string
	phase: DutyPhase
	counts: DutyCounts | null
	mine: boolean
	/** management: the timing's rounds (from its list, or planned ahead before the list) */
	rounds?: (DutyRounds & { names: string[] }) | null
	rounds_planned?: boolean
	/** management: the points the timing's settings use */
	default_points?: string[] | null
	/** management: people in the timing's standing team */
	team_size?: number | null
	/** management: today's places and people of the timing's team */
	positions?: { post_label: string; employee: string | null }[] | null
}

/** a bike / walking round planned for me before its list is made */
export interface PlannedRound {
	duty_date: string
	time_label: string
	slot_label: string
	duty_type: DutyType
	partners: string[]
}

export interface MyDuty {
	roster: string
	row: string
	key: string
	time_label: string
	end_label: string
	slot_label: string
	duty_type: DutyType
	post_label: string
	distance_m: number | null
	substitute_for_name: string | null
	/** the other people on the same round */
	partners: string[]
	reached: boolean
	reached_at: string | null
	opens_at: string
	closes_at: string
	phase: DutyPhase
}

export interface DutyTeamMember {
	employee: string
	employee_name: string
	user: string | null
	photo: string | null
	present: boolean
	/** keys (HH:MM) of the timings this person stands in */
	timings: string[]
	timing_labels: string[]
}

export type DutySide = "Left" | "Right"

export interface DutyPost {
	post_label: string
	distance_m: number
	landmark: string | null
	is_gate: boolean
	side?: DutySide
	/** place along the street: 0 = start (top of the map), 100 = end */
	position_pct?: number
}

export const LANDMARK_KINDS = ["Shop", "Grocery", "Juice", "Tailor", "Food", "Dog House", "Tuition", "Hostel", "House", "Other"] as const
export type DutyLandmarkKind = (typeof LANDMARK_KINDS)[number]

/** a building drawn beside the street, as on management's map */
export interface DutyLandmark {
	label: string
	kind: DutyLandmarkKind
	side: DutySide
	position_pct: number
}

export interface DutyPerson {
	employee: string
	employee_name: string
	designation: string | null
	user_id: string | null
	present: boolean
	/** in any timing's standing team */
	in_team: boolean
	/** keys (HH:MM) of the timings this person stands in */
	timings: string[]
}

export interface DutyRounds {
	bike_rider: string | null
	pillion: string | null
	walkers: string[]
}

export interface DutyView {
	place_name: string
	street_name: string
	street_start: string
	street_end: string
	date: string
	today: string
	now: string
	can_manage: boolean
	is_member: boolean
	enabled: boolean
	slots: DutySlot[]
	selected: string | null
	roster: DutyRoster | null
	mine: MyDuty[]
	posts: DutyPost[]
	landmarks?: DutyLandmark[]
	max_standing?: number
	/** management only */
	team?: DutyTeamMember[]
	substitutes?: { employee: string; employee_name: string; substitute: string; substitute_name: string }[]
	last_rounds?: DutyRounds
	/** staff: my rounds planned for later timings / days */
	planned?: PlannedRound[]
}

export interface DutyTeamEntry {
	employee: string
	employee_name: string
	designation?: string | null
	has_user?: boolean
	/** always stands at the tuition gate in this timing (does not rotate) */
	at_gate?: boolean
	is_active: boolean
}

/** a timing with its own standing team */
export interface DutySettingsSlot {
	slot_label: string
	leave_time: string
	duty_minutes: number
	/** how many staff stand: 0 = every active point (at most max_standing) */
	staff_count: number
	/** the points used when fewer staff than points stand */
	points: string[]
	is_active: boolean
	members: DutyTeamEntry[]
	/** who stands where today (saved settings); read only */
	today_positions?: { post_label: string; employee_name: string | null; for_name: string | null }[]
}

export interface DutySettings {
	enabled: boolean
	place_name: string
	street_name: string
	street_start: string
	street_end: string
	generate_before_minutes: number
	reach_before_minutes: number
	slots: DutySettingsSlot[]
	posts: { post_label: string; distance_m: number; landmark: string; is_gate: boolean; side: DutySide; position_pct: number; is_active: boolean }[]
	landmarks: DutyLandmark[]
	/** at most this many staff stand in one timing */
	max_standing?: number
	employees: { employee: string; employee_name: string; designation: string | null; user_id: string | null }[]
}

export const dutyView = (date?: string, leave_time?: string) => call<DutyView>("duty.view", { date, leave_time })
export const myDuties = () => call<{ member: boolean; rows: MyDuty[] }>("duty.mine")
export const markReached = (roster: string, row: string, pos?: { latitude: number; longitude: number; accuracy: number } | null) =>
	post<{ reached: boolean; reached_at: string; place: string }>("duty.mark_reached", { roster, row, ...(pos ?? {}) })
export const setReached = (roster: string, row: string, reached: boolean) => post<{ reached: boolean }>("duty.set_reached", { roster, row, reached: reached ? 1 : 0 })
export const swapDuty = (roster: string, row: string, other_row: string) => post<{ ok: boolean }>("duty.swap", { roster, row, other_row })
export const replaceForDay = (employee: string, substitute: string | null, date?: string) =>
	post<{ ok: boolean; timings_updated: number }>("duty.replace_for_day", { employee, substitute: substitute ?? "", date })
export const setRounds = (roster: string, r: DutyRounds) =>
	post<{ ok: boolean }>("duty.set_rounds", { roster, bike_rider: r.bike_rider ?? "", pillion: r.pillion ?? "", walkers: JSON.stringify(r.walkers) })
/** Rounds for one or more timings of a day (today or later), with or without their list yet. */
export const planRounds = (date: string, leave_times: string[], r: DutyRounds) =>
	post<{ ok: boolean; lists_updated: number; planned: number }>("duty.plan_rounds", {
		date,
		leave_times: JSON.stringify(leave_times),
		bike_rider: r.bike_rider ?? "",
		pillion: r.pillion ?? "",
		walkers: JSON.stringify(r.walkers),
	})
export const dutyPeople = (date?: string) => call<DutyPerson[]>("duty.people", { date })
/** how many staff stand in a list made by hand, and at which points (when fewer than all) */
export interface DutyAllocation {
	staff_count: number
	points: string[]
}
export const allocateNow = (leave_time: string, a: DutyAllocation) =>
	post<{ roster: string }>("duty.allocate_now", { leave_time, staff_count: a.staff_count, points: JSON.stringify(a.points) })
/** "Add staff" for one timing: who stands at each chosen place; today's list is made right away. */
export const staffTiming = (leave_time: string, places: { post_label: string; employee: string }[]) =>
	post<{ ok: boolean; roster: string | null; allocated: boolean; note?: string }>("duty.staff_timing", { leave_time, places: JSON.stringify(places) })
/** Save how many staff stand in a timing (and where) before its list is made. */
export const setSlotStaff = (leave_time: string, a: DutyAllocation) =>
	post<{ ok: boolean; points: string[] }>("duty.set_slot_staff", { leave_time, staff_count: a.staff_count, points: JSON.stringify(a.points) })
export const reallocate = (roster: string, a: DutyAllocation) =>
	post<{ roster: string | null }>("duty.reallocate", { roster, staff_count: a.staff_count, points: JSON.stringify(a.points) })

export interface DutyReportRow {
	duty_date: string
	time_label: string
	slot_label: string
	duty_type: DutyType
	place: string
	employee: string
	employee_name: string
	substitute_for_name: string | null
	reached_at: string | null
	/** minutes after the timing's start (negative = early) */
	minutes_late: number | null
	status: "reached" | "missed" | "waiting"
	by_manager: boolean
	has_location: boolean
}
export interface DutyReportPerson {
	employee: string
	employee_name: string
	duties: number
	reached: number
	on_time: number
	late: number
	missed: number
}
export interface DutyReport {
	from_date: string
	to_date: string
	rows: DutyReportRow[]
	people: DutyReportPerson[]
}
export const dutyReport = (from_date: string, to_date: string) => call<DutyReport>("duty.report", { from_date, to_date })
export const getDutySettings = () => call<DutySettings>("duty.get_settings")
export const saveDutySettings = (data: Omit<DutySettings, "employees">) => post<DutySettings>("duty.save_settings", { data })

export const DUTY_LABEL: Record<DutyType, string> = {
	Standing: "Standing",
	"Bike Rider": "Bike round · rider",
	Pillion: "Bike round · pillion",
	Walking: "Walking round",
}

/** "4:52 PM" from a server datetime. */
export function timeOf(value: string | null | undefined): string {
	if (!value) return ""
	const d = new Date(value.replace(" ", "T").replace(/\.\d+$/, ""))
	// always 12-hour with AM/PM (Indian style), whatever the phone's 24-hour setting
	return Number.isNaN(d.getTime()) ? "" : time12(d)
}

/** Best-effort phone location for "Place reached" (never blocks the confirmation). */
export function currentPosition(timeoutMs = 8000): Promise<{ latitude: number; longitude: number; accuracy: number } | null> {
	if (!("geolocation" in navigator)) return Promise.resolve(null)
	return new Promise((resolve) => {
		const done = window.setTimeout(() => resolve(null), timeoutMs + 500)
		navigator.geolocation.getCurrentPosition(
			(p) => {
				window.clearTimeout(done)
				resolve({ latitude: p.coords.latitude, longitude: p.coords.longitude, accuracy: Math.round(p.coords.accuracy) })
			},
			() => {
				window.clearTimeout(done)
				resolve(null)
			},
			{ enableHighAccuracy: true, timeout: timeoutMs, maximumAge: 30_000 },
		)
	})
}
