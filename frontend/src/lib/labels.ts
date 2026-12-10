import type { IssueStatus, Priority } from "@/api/types"

/** Staff see three business states; the workflow has five. */
export const STATUS_META: Record<IssueStatus, { label: string; tone: string; dot: string }> = {
	Received: { label: "Received", tone: "bg-ink-100 text-ink-700 ring-ink-200", dot: "bg-ink-400" },
	"In Progress": { label: "In Progress", tone: "bg-brand-50 text-brand-700 ring-brand-200", dot: "bg-brand-500" },
	"Solution Submitted": {
		label: "Awaiting your review",
		tone: "bg-violet-50 text-violet-700 ring-violet-200",
		dot: "bg-violet-500",
	},
	Resolved: { label: "Resolved", tone: "bg-emerald-50 text-emerald-700 ring-emerald-200", dot: "bg-emerald-500" },
	Reopened: { label: "Reopened", tone: "bg-amber-50 text-amber-800 ring-amber-200", dot: "bg-amber-500" },
}

/** Management sees the precise workflow label. */
export function statusLabel(status: IssueStatus, forManagement: boolean): string {
	if (status === "Solution Submitted") return forManagement ? "Solution Submitted" : "Awaiting your review"
	return STATUS_META[status]?.label ?? status
}

export const PRIORITY_META: Record<Priority, { label: string; tone: string }> = {
	Urgent: { label: "Urgent", tone: "bg-red-50 text-red-700 ring-red-200" },
	Normal: { label: "Normal", tone: "bg-ink-50 text-ink-600 ring-ink-200" },
	"Idea / Feedback": { label: "Idea", tone: "bg-amber-50 text-amber-800 ring-amber-200" },
}
