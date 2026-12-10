/** Indian style everywhere: 12-hour time with AM/PM, "10 Dec 2026" dates, whatever the phone's settings. */
export const LOCALE = "en-IN"

/** "6:05 PM" */
export function time12(d: Date): string {
	return d.toLocaleTimeString(LOCALE, { hour: "numeric", minute: "2-digit", hour12: true }).toUpperCase()
}

/** "18:05" (a time of day, as stored) -> "6:05 PM" */
export function hhmm12(value: string | null | undefined): string {
	const m = /^(\d{1,2}):(\d{2})/.exec(value || "")
	if (!m) return value || ""
	const h = Number(m[1])
	return `${h % 12 || 12}:${m[2]} ${h < 12 ? "AM" : "PM"}`
}

/** Frappe sends naive "YYYY-MM-DD HH:mm:ss(.ffffff)" in the site's timezone; treat as local time. */
export function parseDate(value: string | null | undefined): Date | null {
	if (!value) return null
	// a bare date ("2026-11-10") would be read as UTC midnight; give it a local time
	const iso = /^\d{4}-\d{2}-\d{2}$/.test(value) ? `${value}T00:00:00` : value.replace(" ", "T").replace(/\.\d+$/, "")
	const d = new Date(iso)
	return Number.isNaN(d.getTime()) ? null : d
}

export function timeAgo(value: string | null | undefined, now: Date = new Date()): string {
	const d = parseDate(value)
	if (!d) return ""
	const s = Math.round((now.getTime() - d.getTime()) / 1000)
	if (s < 45) return "just now"
	const m = Math.round(s / 60)
	if (m < 60) return `${m} min ago`
	const h = Math.round(m / 60)
	if (h < 24) return `${h} hr${h === 1 ? "" : "s"} ago`
	const days = Math.round(h / 24)
	if (days < 7) return days === 1 ? "yesterday" : `${days} days ago`
	return formatDate(value)
}

export function formatDate(value: string | null | undefined): string {
	const d = parseDate(value)
	return d ? d.toLocaleDateString(LOCALE, { day: "numeric", month: "short", year: "numeric" }) : ""
}

export function formatDateTime(value: string | null | undefined): string {
	const d = parseDate(value)
	return d ? `${d.toLocaleDateString(LOCALE, { day: "numeric", month: "short" })}, ${time12(d)}` : ""
}

/** 3725 -> "1h 2m", 86400*2+3600 -> "2d 1h" */
export function humanDuration(seconds: number | null | undefined): string {
	if (seconds == null || Number.isNaN(seconds)) return ""
	const s = Math.max(0, Math.floor(seconds))
	const d = Math.floor(s / 86400)
	const h = Math.floor((s % 86400) / 3600)
	const m = Math.floor((s % 3600) / 60)
	if (d) return h ? `${d}d ${h}h` : `${d}d`
	if (h) return m ? `${h}h ${m}m` : `${h}h`
	if (m) return `${m}m`
	return `${s}s`
}

/** 65 -> "1:05" */
export function clock(seconds: number | null | undefined): string {
	const s = Math.max(0, Math.floor(seconds ?? 0))
	return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`
}

export function initials(name: string | null | undefined): string {
	const parts = (name || "").replace(/[^\p{L}\s]/gu, " ").trim().split(/\s+/).filter(Boolean)
	if (!parts.length) return "?"
	const pick = parts.length > 1 ? [parts[0], parts[parts.length - 1]] : [parts[0]]
	return pick.map((p) => p[0]!.toUpperCase()).join("")
}
