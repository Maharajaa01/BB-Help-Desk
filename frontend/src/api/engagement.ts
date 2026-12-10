import { call } from "./client"
import type { AttachmentRef, Attachment } from "./types"

const post = <T>(name: string, args: Record<string, unknown>) => call<T>(name, args, { method: "POST" })

// ------------------------------------------------------------------ suggestions
export const SUGGESTION_CATEGORIES = [
	"Teaching Improvement",
	"Classroom Facilities",
	"Student Management",
	"Staff Welfare",
	"Technology",
	"Administration",
	"Infrastructure",
	"Other",
] as const
export type SuggestionCategory = (typeof SUGGESTION_CATEGORIES)[number]
export const SUGGESTION_STATUSES = [
	"Submitted",
	"Under Review",
	"Approved",
	"In Progress",
	"Implemented",
	"Rejected",
	"Closed",
] as const
export type SuggestionStatus = (typeof SUGGESTION_STATUSES)[number]
export type SuggestionVisibility = "All Staff" | "Management Only" | "Anonymous to Other Staff"

export interface SuggestionCard {
	name: string
	title: string
	excerpt: string
	category: SuggestionCategory
	status: SuggestionStatus
	visibility: SuggestionVisibility
	department: string | null
	vote_count: number
	comment_count: number
	creation: string
	author: { name: string; designation?: string | null; anonymous: boolean }
	mine: boolean
	voted: boolean
	can_vote: boolean
	has_response: boolean
	hidden?: number
	project?: string | null
	project_name?: string | null
}
export interface SuggestionDetail extends SuggestionCard {
	description: string
	attachments: Attachment[]
	comments: {
		name: string
		content: string | null
		is_management: 0 | 1
		commented_by_name: string
		by_author: boolean
		mine: boolean
		creation: string
		attachments: Attachment[]
	}[]
	history: { event: string; from_status: string | null; to_status: string | null; remarks: string | null; changed_by_name: string; changed_on: string }[]
	response: { content: string; at: string } | null
	implemented: boolean
	vote_block_reason: string | null
	can_manage: boolean
	can_comment: boolean
	can_reopen: boolean
	can_set_project?: boolean
}
export interface Paged<T> {
	rows: T[]
	total: number
	start: number
}
export interface SuggestionQuery {
	sort?: "newest" | "votes"
	scope?: "all" | "mine" | "open"
	status?: string
	category?: string
	department?: string
	search?: string
	date_from?: string
	date_to?: string
	start?: number
	page_length?: number
	project?: string
}
export interface NewSuggestion {
	title: string
	description: string
	category?: string
	visibility: SuggestionVisibility
	department?: string | null
	project?: string | null
	attachments: AttachmentRef[]
}
export interface SuggestionDashboard {
	total: number
	by_status: Record<SuggestionStatus, number>
	implementation_rate: number
	by_category: { label: string; n: number }[]
	by_department: { label: string; n: number }[]
	monthly: { month: string; n: number; implemented: number }[]
	top: SuggestionCard[]
}

export const listSuggestions = (q: SuggestionQuery, signal?: AbortSignal) =>
	call<Paged<SuggestionCard>>("suggestions.list_suggestions", { ...q }, { signal })
export const getSuggestion = (name: string) => call<SuggestionDetail>("suggestions.get", { name })
export const createSuggestion = (data: NewSuggestion) => post<{ name: string }>("suggestions.create", { ...data })
export const voteSuggestion = (name: string, on: boolean) =>
	post<{ voted: boolean; vote_count: number }>(on ? "suggestions.vote" : "suggestions.unvote", { name })
export const commentSuggestion = (name: string, content: string, attachments: AttachmentRef[] = []) =>
	post<{ name: string }>("suggestions.comment", { name, content, attachments })
export const reopenSuggestion = (name: string, reason: string) => post<{ status: string }>("suggestions.reopen", { name, reason })
export const updateSuggestionStatus = (name: string, status: string, remarks?: string) =>
	post<{ status: string }>("suggestions.update_status", { name, status, remarks })
export const hideSuggestion = (name: string, hidden: boolean, reason?: string) =>
	post<{ hidden: number }>("suggestions.set_hidden", { name, hidden: hidden ? 1 : 0, reason })
export const suggestionDashboard = (f: Record<string, string | undefined>) =>
	call<SuggestionDashboard>("suggestions.dashboard", { ...f })

// ------------------------------------------------------------------ announcements
export const ANNOUNCEMENT_CATEGORIES = ["General", "Important", "Policy Update", "Meeting", "Holiday", "Academic Update", "Emergency"] as const
export const AUDIENCES = ["All Staff", "Managers", "Senior Managers", "Specific Departments", "Selected Employees"] as const
export type AnnouncementPriority = "Normal" | "Important" | "Critical"
export type AnnouncementStatus = "Draft" | "Published" | "Expired" | "Archived"
export interface AnnouncementStats {
	target: number
	viewed: number
	acknowledged: number
	not_viewed: number
	not_acknowledged: number
	ack_percent: number
	view_percent: number
}
export interface AnnouncementCard {
	name: string
	title: string
	excerpt: string
	category: string
	priority: AnnouncementPriority
	status: AnnouncementStatus
	pinned: number
	require_acknowledgement: number
	publish_date: string | null
	expiry_date: string | null
	author: string
	viewed: boolean
	acknowledged: boolean
	attachment_count: number
	stats?: AnnouncementStats | null
	target_audience?: string
}
export interface AnnouncementDetail extends AnnouncementCard {
	description: string
	attachments: Attachment[]
	is_recipient: boolean
	can_acknowledge: boolean
	acknowledged_at: string | null
	can_manage: boolean
	target_audience?: string
	department?: string | null
	selected_departments?: string[]
	selected_employees?: { employee: string; employee_name: string }[]
	raw_attachments?: { attachment_type: string; file_url: string; duration?: number | null }[]
}
export interface PendingAnnouncement {
	name: string
	title: string
	priority: AnnouncementPriority
	require_acknowledgement: number
}
export interface AnnouncementValues {
	title: string
	description: string
	category: string
	priority: AnnouncementPriority
	target_audience: string
	department?: string | null
	selected_departments?: string[]
	selected_employees?: string[]
	publish_date?: string | null
	expiry_date?: string | null
	pinned: boolean
	require_acknowledgement: boolean
}
export interface AckRow {
	announcement: string
	title: string
	employee: string | null
	employee_name: string
	department: string | null
	viewed_at: string | null
	acknowledged_at: string | null
	require_acknowledgement: number
}

export const announcementFeed = (section: "important" | "recent" | "archived", search?: string, start = 0) =>
	call<Paged<AnnouncementCard>>("announcements.feed", { section, search, start })
export const getAnnouncement = (name: string) => call<AnnouncementDetail>("announcements.get", { name })
export const acknowledgeAnnouncement = (name: string) => post<{ acknowledged_at: string }>("announcements.acknowledge", { name })
export const saveAnnouncement = (values: AnnouncementValues, name: string | null, attachments: AttachmentRef[], keep?: string[]) =>
	post<{ name: string; status: string }>("announcements.save", { values, name, attachments, keep_attachments: keep })
export const publishAnnouncement = (name: string) => post<{ status: string; target_count: number }>("announcements.publish", { name })
export const archiveAnnouncement = (name: string, archived = true) =>
	post<{ status: string }>("announcements.archive", { name, archived: archived ? 1 : 0 })
export const deleteAnnouncementDraft = (name: string) => post<{ deleted: string }>("announcements.delete_draft", { name })
export const manageAnnouncements = (status?: string, search?: string, start = 0) =>
	call<Paged<AnnouncementCard>>("announcements.manage_list", { status, search, start })
export const announcementReport = (f: Record<string, string | number | undefined>) =>
	call<Paged<AckRow> & { summary: AnnouncementStats; announcements: { name: string; title: string }[] }>("announcements.report", { ...f })
export const pickEmployees = (search: string) =>
	call<{ name: string; employee_name: string; department: string | null; designation: string | null }[]>("announcements.employees", { search })

// ------------------------------------------------------------------ satisfaction
export interface SatSummary {
	responses: number
	rated: number
	average: number | null
	satisfaction_percent: number | null
	positive: number
}
export interface SatDashboard extends SatSummary {
	very_satisfied: number
	dissatisfied: number
	solution_ok: number
	solution_not_ok: number
	problem_solved: { Yes: number; Partially: number; No: number }
	reopened_issues: number
	distribution: { score: number; label: string; n: number; percent: number }[]
	by_department: ({ label: string } & SatSummary)[]
	by_manager: ({ label: string; user: string | null } & SatSummary)[]
	monthly: ({ month: string } & SatSummary)[]
}
export interface ManagerPerf {
	user: string
	name: string
	handled: number
	resolved: number
	avg_first_response: number | null
	avg_resolution: number | null
	reopened: number
	responses: number
	average: number | null
	satisfaction_percent: number | null
	positive: number
}
export interface MyFeedback {
	rows: { issue: string; subject: string; cycle: number; verdict: string; score: number | null; problem_solved: string | null; feedback: string | null; submitted_on: string }[]
	waiting: { name: string; subject: string; solution_submitted_at: string; assigned_to_name: string | null }[]
}
export const satisfactionDashboard = (f: Record<string, string | undefined>) => call<SatDashboard>("satisfaction.dashboard", { ...f })
export const managerPerformance = (f: Record<string, string | undefined>) => call<ManagerPerf[]>("satisfaction.manager_performance", { ...f })
export const myFeedback = () => call<MyFeedback>("satisfaction.my_feedback")

// ------------------------------------------------------------------ notifications
export interface Note {
	name: string
	subject: string
	document_type: string
	document_name: string
	read: 0 | 1
	creation: string
	link: string
}
export const inbox = () => call<{ rows: Note[]; unread: number }>("notifications.inbox")
export const markRead = (name?: string) => post<{ unread: number }>("notifications.mark_read", { name })
export const sendTestPush = () => post<{ ok: boolean }>("notifications.send_test_push", {})
