import type { ProjectStatus } from "@/api/types"

export const PROJECT_STATUS_BADGE: Record<ProjectStatus, string> = {
	Active: "bg-emerald-50 text-emerald-700 ring-emerald-200",
	"On Hold": "bg-amber-50 text-amber-800 ring-amber-200",
	Completed: "bg-ink-100 text-ink-600 ring-ink-200",
}
