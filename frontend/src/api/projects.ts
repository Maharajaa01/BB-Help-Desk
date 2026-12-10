import { call } from "./client"
import type { Project, ProjectList, ProjectOption, ProjectStatus } from "./types"

const post = <T>(name: string, args: Record<string, unknown>) => call<T>(name, args, { method: "POST" })

export const PROJECT_STATUSES: ProjectStatus[] = ["Active", "On Hold", "Completed"]

export interface ProjectInput {
	project_name: string
	description?: string | null
	start_date?: string | null
	end_date?: string | null
	status?: ProjectStatus
}

export const listProjects = (status?: ProjectStatus | "", search?: string) =>
	call<ProjectList>("projects.list_projects", { status, search })
export const getProject = (name: string) => call<Project>("projects.get", { name })
export const projectOptions = () => call<ProjectOption[]>("projects.options")
export const createProject = (data: ProjectInput) => post<Project>("projects.create", { ...data })
export const updateProject = (name: string, data: ProjectInput) => post<Project>("projects.update", { name, ...data })
export const setProjectStatus = (name: string, status: ProjectStatus) =>
	post<{ status: ProjectStatus }>("projects.set_status", { name, status })
export const removeProject = (name: string) => post<{ removed: string }>("projects.remove", { name })

export type ProjectLinkKind = "issue" | "idea" | "task"
export const setProjectLink = (kind: ProjectLinkKind, name: string, project: string | null) =>
	post<{ project: string | null; project_name: string | null }>("projects.set_link", { kind, name, project: project ?? "" })
