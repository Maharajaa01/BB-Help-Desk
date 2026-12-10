import type { AnnouncementPriority, SuggestionStatus } from "@/api/engagement"

export const SUGGESTION_STATUS_TONE: Record<SuggestionStatus, string> = {
	Submitted: "bg-ink-100 text-ink-700 ring-ink-200",
	"Under Review": "bg-sky-50 text-sky-700 ring-sky-200",
	Approved: "bg-brand-50 text-brand-700 ring-brand-200",
	"In Progress": "bg-violet-50 text-violet-700 ring-violet-200",
	Implemented: "bg-emerald-50 text-emerald-700 ring-emerald-200",
	Rejected: "bg-red-50 text-red-700 ring-red-200",
	Closed: "bg-ink-100 text-ink-500 ring-ink-200",
}

export const PRIORITY_TONE: Record<AnnouncementPriority, string> = {
	Normal: "bg-ink-100 text-ink-600 ring-ink-200",
	Important: "bg-amber-50 text-amber-800 ring-amber-200",
	Critical: "bg-red-600 text-white ring-red-600",
}

/** Diverging satisfaction scale (1 very dissatisfied … 5 very satisfied): orange ↔ grey ↔ blue. */
export const SATISFACTION_COLORS = ["#c2410c", "#fdba74", "#d4d4d8", "#93c5fd", "#1d4ed8"]
export const SATISFACTION_FACES = ["😞", "🙁", "😐", "🙂", "😄"]
export const SATISFACTION_LABELS = ["Very Dissatisfied", "Dissatisfied", "Neutral", "Satisfied", "Very Satisfied"]

export function monthLabel(ym: string): string {
	const [y, m] = ym.split("-").map(Number)
	return new Date(y!, (m ?? 1) - 1, 1).toLocaleDateString("en-IN", { month: "short" })
}
