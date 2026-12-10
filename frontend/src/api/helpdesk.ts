import { call, upload } from "./client"
import type {
	AttachmentKind,
	AttachmentRef,
	Boot,
	IssueDetail,
	IssueList,
	IssueType,
	IssueView,
	Person,
	Priority,
	RequestType,
	ReviewStatus,
	StagedUpload,
	Summary,
	Task,
	TaskAssignee,
	TaskBoard,
	TaskDesignationPeople,
	TaskGivenBy,
	TaskList,
	TaskStatus,
	Todo,
	TodoList,
	TodoPriority,
	Visibility,
} from "./types"

export const getBoot = () => call<Boot>("session.get_boot")

export interface NewIssue {
	subject: string
	description: string
	issue_type: IssueType
	priority: Priority
	visibility: Visibility
	department?: string | null
	helpdesk_class?: string | null
	project?: string | null
	/** "Report App Issue": which app, and whether it is a problem or a feature request */
	app_name?: string | null
	request_type?: RequestType | null
	attachments: AttachmentRef[]
}

export const createIssue = (data: NewIssue) =>
	call<{ name: string; status: string }>("issues.create_issue", { ...data }, { method: "POST" })

export interface ListArgs {
	view: IssueView
	status?: string
	priority?: string
	issue_type?: string
	search?: string
	start?: number
	page_length?: number
	project?: string
	/** "app": app issues / feature requests only; "general": everything else */
	kind?: "app" | "general"
	app_name?: string
	request_type?: string
}

export const listIssues = (args: ListArgs, signal?: AbortSignal) =>
	call<IssueList>("issues.list_issues", { ...args }, { signal })

export const mySummary = () => call<Summary>("issues.my_summary")

export const getIssue = (name: string) => call<IssueDetail>("issues.get_issue", { name })

export const addComment = (issue: string, content: string, attachments: AttachmentRef[], internal = false) =>
	call<{ name: string }>(
		"issues.add_comment",
		{ issue, content, attachments, internal: internal ? 1 : 0 },
		{ method: "POST" },
	)

export const uploadAttachment = (blob: Blob, fileName: string, kind: AttachmentKind, onProgress?: (f: number) => void) =>
	upload<StagedUpload>("issues.upload", blob, fileName, { kind }, onProgress)

// ------------------------------------------------------------------ workflow actions
const post = <T>(name: string, args: Record<string, unknown>) => call<T>(name, args, { method: "POST" })

export const acceptIssue = (name: string, note?: string) => post<{ status: string }>("issues.accept", { name, note })
export const assignIssue = (name: string, user: string, note?: string) =>
	post<{ assigned_to: Person }>("issues.assign", { name, user, note })
export const submitSolution = (name: string, content: string, attachments: AttachmentRef[]) =>
	post<{ status: string }>("issues.submit_solution", { name, content, attachments })
export const closeIssue = (name: string, note?: string) => post<{ status: string }>("issues.close", { name, note })
export const rateIssue = (name: string, rating: number) => post<{ rated: boolean }>("issues.rate", { name, rating })
export const reviewIdea = (name: string, review_status: ReviewStatus, notes: string, close: boolean) =>
	post<{ status: string }>("issues.review_idea", { name, review_status, notes, close: close ? 1 : 0 })
export interface SatisfactionInput {
	rating: number
	feedback: string
	problem_solved: "" | "Yes" | "No" | "Partially"
	attachments: AttachmentRef[]
}
export const confirmSolution = (name: string, f: SatisfactionInput) => post<{ status: string }>("issues.confirm", { name, ...f })
export const reopenIssue = (name: string, reason: string, f?: Omit<SatisfactionInput, "feedback">) =>
	post<{ status: string }>("issues.reopen", { name, reason, ...(f ?? {}) })

// ------------------------------------------------------------------ to-dos
export const listTodos = (scope: "mine" | "given", status: "Open" | "Closed") =>
	call<TodoList>("todos.list_todos", { scope, status })
export const todoPeople = () => call<Person[]>("todos.people")
export interface NewTodo {
	text: string
	date?: string | null
	priority: TodoPriority
	allocated_to?: string | null
	issue?: string | null
}
export const addTodo = (data: NewTodo) => post<Todo>("todos.add_todo", { ...data })
export const addTodos = (data: Omit<NewTodo, "text" | "issue"> & { texts: string[] }) =>
	post<{ rows: Todo[] }>("todos.add_todos", { ...data })
export const setTodoDone = (name: string, done: boolean) => post<{ status: string }>("todos.set_done", { name, done: done ? 1 : 0 })
export const removeTodo = (name: string) => post<{ status: string }>("todos.remove", { name })

// ------------------------------------------------------------------ tasks
export type TaskScope = "mine" | "given" | "designation" | "project"
export const taskBoard = () => call<TaskBoard>("tasks.board")
export const listTasks = (
	scope: TaskScope,
	/** "active" | "completed"; the project list also takes "all" or an exact task status */
	status: "active" | "completed" | "all" | TaskStatus,
	designation?: string,
	assignedTo?: string,
	project?: string,
) =>
	call<TaskList>("tasks.list_tasks", {
		scope,
		status,
		designation: designation ?? "",
		assigned_to: assignedTo ?? "",
		project: project ?? "",
	})
export const designationPeople = (designation: string) => call<TaskDesignationPeople>("tasks.designation_people", { designation })
export const taskPeople = () => call<TaskAssignee[]>("tasks.people")
export interface NewTaskData {
	assigned_to?: string | null
	due_date: string
	given_by: TaskGivenBy
	project?: string | null
}
export const addTask = (data: NewTaskData & { title: string }) => post<Task>("tasks.add_task", { ...data })
export const addTasks = (data: NewTaskData & { titles: string[] }) =>
	post<{ rows: Task[] }>("tasks.add_tasks", { ...data })
export const setTaskStatus = (name: string, status: TaskStatus) => post<{ status: TaskStatus }>("tasks.set_status", { name, status })
export const removeTask = (name: string) => post<{ removed: string }>("tasks.remove", { name })

// ------------------------------------------------------------------ account
export const resetOptions = () => call<{ email: boolean }>("account.reset_options")
export const changePassword = (old_password: string, new_password: string) =>
	post<{ ok: boolean }>("account.change_password", { old_password, new_password })
export const resettableUsers = () => call<Person[]>("account.resettable_users")
export const resetUserPassword = (user: string) =>
	post<{ user: string; temporary_password: string }>("account.reset_user_password", { user })
