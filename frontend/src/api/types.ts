export type IssueStatus = "Received" | "In Progress" | "Solution Submitted" | "Resolved" | "Reopened"
export type Priority = "Urgent" | "Normal" | "Idea / Feedback"
export type Visibility = "Management Team" | "MD Only" | "Software Developer"
export type IssueType = "Complaint" | "Struggle" | "Suggestion" | "Feedback"
export type RequestType = "Issue" | "Feature Request"
export type AttachmentKind = "Photo" | "Voice" | "File"
export type StatusGroup = "open" | "awaiting" | "resolved"
export type IssueView = "mine" | "all" | "assigned"

export interface Boot {
	user: string
	full_name: string
	has_access: boolean
	roles: { staff: boolean; manager: boolean; senior_manager: boolean; md: boolean; management: boolean; developer?: boolean }
	employee?: { name: string; employee_name: string; department: string | null; designation: string | null } | null
	options?: { departments: string[]; classes: string[]; projects?: ProjectOption[]; apps?: string[] }
	limits?: {
		voice_max_seconds: number
		issue_max_photos: number
		comment_max_photos: number
		photo_max_mb: number
		announcement_audio_max_seconds?: number
	}
	unread_notifications?: number
	pending_announcements?: { name: string; title: string; priority: "Normal" | "Important" | "Critical"; require_acknowledgement: number }[]
	settings?: { allow_self_vote: boolean }
	/** set when phone notifications (OneSignal web push) are switched on for the site */
	push?: { app_id: string } | null
	/** street duty: mapped employees see the Duty screen; management also edits it */
	duty?: { member: boolean; manage: boolean }
}

export interface IssueRow {
	name: string
	subject: string
	issue_type: IssueType
	priority: Priority
	status: IssueStatus
	visibility: Visibility
	department: string | null
	helpdesk_class: string | null
	project?: string | null
	project_name?: string | null
	app_name?: string | null
	request_type?: RequestType | null
	raised_by: string
	employee_name: string | null
	assigned_to: string | null
	assigned_to_name: string | null
	creation: string
	modified: string
	due_by: string | null
	is_overdue: 0 | 1
	escalation_level: number
}

export interface IssueList {
	rows: IssueRow[]
	total: number
	start: number
	page_length: number
}

export interface Summary {
	counts: Record<StatusGroup, number>
	awaiting: IssueRow[]
	recent: IssueRow[]
	team?: TeamSummary
	ideas?: Record<"new" | "selected" | "rejected" | "used", number>
	/** app issues / feature requests: everything for the developer and MD (handles), own reports otherwise */
	apps?: { handles: boolean; counts: Record<"issues" | "features" | "awaiting" | "resolved", number> }
}

export interface Attachment {
	attachment_type: AttachmentKind | "File"
	file_url: string
	duration: number | null
}

export interface Comment {
	name: string
	comment_type: "Comment" | "Progress Update" | "Management Remark" | "Solution"
	is_internal: 0 | 1
	content: string | null
	commented_by: string
	commented_by_name: string | null
	creation: string
	attachments: Attachment[]
}

export interface HistoryEntry {
	event: string
	from_status: string | null
	to_status: string | null
	changed_by_name: string | null
	changed_on: string
	remarks: string | null
}

export interface IssueDetail {
	name: string
	subject: string
	description: string
	issue_type: IssueType
	priority: Priority
	visibility: Visibility
	status: IssueStatus
	department: string | null
	helpdesk_class: string | null
	project: { name: string; project_name: string | null } | null
	app_name: string | null
	request_type: RequestType | null
	reporter: { user: string; name: string | null; designation: string | null }
	assigned_to: { user: string; name: string | null } | null
	creation: string
	elapsed_seconds: number
	ack_due_by: string | null
	due_by: string | null
	acknowledged_at: string | null
	first_response_time: number | null
	resolved_at: string | null
	resolution_time: number | null
	is_overdue: 0 | 1
	escalation_level: number
	escalated_at: string | null
	reopen_count: number
	attachments: Attachment[]
	comments: Comment[]
	solution: Comment | null
	history: HistoryEntry[]
	closed_by: string | null
	review: { status: string | null; review_date: string | null; notes: string | null } | null
	viewer: {
		is_reporter: boolean
		is_management: boolean
		can_comment: boolean
		can_add_internal: boolean
		can_set_project?: boolean
		actions: IssueAction[]
	}
	assignees?: Person[]
	confidential?: boolean
	feedback: {
		cycle: number
		verdict: "Solution OK" | "Solution Not OK"
		score: number | null
		problem_solved: string | null
		feedback: string | null
		submitted_on: string
	}[]
	cycle: number
}

export type IssueAction = "accept" | "assign" | "solution" | "close" | "review" | "close_idea" | "confirm" | "reopen" | "rate"
export type ReviewStatus = "Pending Review" | "Reviewed" | "Planned" | "Implemented" | "Not Planned"

export interface Person {
	user: string
	name: string | null
}

export interface TeamSummary {
	by_status: Record<"Received" | "In Progress" | "Solution Submitted" | "Reopened", number>
	waiting: IssueRow[]
}

export type TodoPriority = "High" | "Medium" | "Low"
export interface Todo {
	name: string
	text: string
	status: "Open" | "Closed"
	priority: TodoPriority
	date: string | null
	issue: string | null
	reference_type: string | null
	allocated_to: Person
	assigned_by: Person | null
	mine: boolean
	can_remove: boolean
	creation: string
}
export interface TodoList {
	rows: Todo[]
	counts: { mine: number; given: number }
}

/** "Awaiting Closure": the worker finished a task a manager gave; it stays open until the manager closes it */
export type TaskStatus = "Pending" | "In Progress" | "Awaiting Closure" | "Completed"
export interface TaskPerson extends Person {
	/** only for the other person on a task you can see; never your own */
	phone: string | null
	/** shown to management only; null = no photo (show initials) */
	photo?: string | null
}
export interface Task {
	name: string
	title: string
	status: TaskStatus
	due_date: string | null
	project: string | null
	project_name: string | null
	overdue: boolean
	department: string
	/** "" = the person has no designation */
	designation: string
	assigned_to: TaskPerson
	assigned_by: TaskPerson | null
	/** who the task came from; "" on very old tasks */
	given_by: TaskGivenBy | ""
	/** created by the person working on it */
	own: boolean
	mine: boolean
	/** given by a manager / senior manager: the worker's "Done" waits for the giver to close it */
	needs_closure: boolean
	can_update: boolean
	/** may complete (close) the task; the worker of a giver-closes task may not */
	can_close: boolean
	can_remove: boolean
	/** when the worker marked it done */
	submitted_at: string | null
	completed_at: string | null
	creation: string
}
export type TaskGivenBy = "Senior Manager" | "Manager" | "MD" | "Self"
export interface TaskCounts {
	mine: number
	given: number
	/** tasks I gave that are done and waiting for me to close */
	to_close?: number
}
export interface TaskDesignation {
	designation: string
	pending: number
	in_progress: number
	/** done by the worker, waiting for the manager to close */
	awaiting: number
	completed: number
	overdue: number
	active: number
	/** active employees with a login */
	employees: number
}
/** one person on a designation's page, with the tasks filed under that designation */
export interface TaskMember extends TaskPerson {
	department: string
	pending: number
	in_progress: number
	awaiting: number
	/** pending + in progress + awaiting closure */
	active: number
	overdue: number
	completed: number
	/** tasks due today, any status */
	today_total: number
	today_done: number
	/** an employee with this designation (false: listed only for tasks filed here) */
	employee: boolean
}
export interface TaskDesignationPeople {
	designation: string
	people: TaskMember[]
}
export interface TaskBoard {
	counts: TaskCounts
	designations: TaskDesignation[]
}
export interface TaskList {
	rows: Task[]
	counts: TaskCounts
}
export interface TaskAssignee extends Person {
	designation: string
}

export interface StagedUpload {
	file: string
	file_url: string
	kind: AttachmentKind
}

export interface AttachmentRef {
	file: string
	duration?: number
}

// ------------------------------------------------------------------ projects
export interface ProjectOption {
	name: string
	project_name: string
}
export type ProjectStatus = "Active" | "On Hold" | "Completed"
export interface ProjectCount {
	total: number
	open: number
}
export interface Project {
	name: string
	project_name: string
	status: ProjectStatus
	start_date: string | null
	end_date: string | null
	overdue: boolean
	description: string | null
	created_by: { user: string; name: string | null } | null
	creation: string
	counts: {
		/** groups: open / awaiting review / resolved, as on the issue status filter (absent when no issues) */
		issues: ProjectCount & { groups?: Record<StatusGroup, number> }
		ideas: ProjectCount
		tasks: ProjectCount
	}
	can_edit: boolean
	can_delete: boolean
}
export interface ProjectList {
	rows: Project[]
	by_status: Record<ProjectStatus, number>
	can_create: boolean
}
