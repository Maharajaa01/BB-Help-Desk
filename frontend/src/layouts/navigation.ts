import {
	BarChart3,
	ClipboardList,
	FolderKanban,
	Home,
	Inbox,
	Lightbulb,
	ListChecks,
	ListTodo,
	Megaphone,
	MessageSquareHeart,
	Menu,
	Settings2,
	ShieldCheck,
	Smile,
	UserCheck,
} from "lucide-vue-next"
import type { Component } from "vue"
import type { RouteLocationNormalizedLoaded, RouteLocationRaw } from "vue-router"

import type { Boot } from "@/api/types"

export const IDEA = "Idea / Feedback"

export interface NavItem {
	key: string
	label: string
	icon: Component
	to: RouteLocationRaw
}
export interface NavGroup {
	title: string
	items: NavItem[]
}

const ROUTE_KEYS: Record<string, string> = {
	home: "home",
	me: "me",
	more: "more",
	todos: "todos",
	duty: "duty",
	"duty-settings": "duty",
	tasks: "tasks",
	projects: "projects",
	project: "projects",
	suggestions: "ideas",
	suggestion: "ideas",
	"suggestion-new": "ideas",
	"suggestion-review": "ideas-review",
	announcements: "announcements",
	announcement: "announcements",
	"announcement-new": "announcements-manage",
	"announcement-edit": "announcements-manage",
	"announcement-manage": "announcements-manage",
	"announcement-report": "announcements-manage",
	satisfaction: "satisfaction",
	feedback: "feedback",
}

/** Which tab/sidebar item the current route belongs to. */
export function activeKey(route: RouteLocationNormalizedLoaded): string {
	if (route.name === "issues" || route.name === "issue" || route.name === "new") return String(route.query.view || "mine")
	return ROUTE_KEYS[String(route.name)] ?? ""
}

/** Sidebar / More-page keys that light up the "More" tab on phones. */
const MORE_KEYS = new Set(["duty", "more", "me", "todos", "tasks", "projects", "announcements", "announcements-manage", "satisfaction", "feedback", "ideas-review"])
export function tabActive(tabKey: string, key: string): boolean {
	if (tabKey === "more") return MORE_KEYS.has(key)
	if (tabKey === "ideas") return key === "ideas"
	return tabKey === key
}

/** Bottom tab bar (mobile). The centre "+" button is rendered separately. */
export function tabsFor(roles: Boot["roles"]): [NavItem, NavItem, NavItem, NavItem] {
	const view = roles.management ? "all" : "mine"
	return [
		{ key: "home", label: "Home", icon: Home, to: { name: "home" } },
		{ key: view, label: "Issues", icon: Inbox, to: { name: "issues", query: { view } } },
		{ key: "ideas", label: "Ideas", icon: Lightbulb, to: { name: "suggestions" } },
		{ key: "more", label: "More", icon: Menu, to: { name: "more" } },
	]
}

/** Grouped menu: desktop sidebar and the phone "More" page. */
export function menuFor(roles: Boot["roles"], duty?: Boot["duty"]): NavGroup[] {
	const groups: NavGroup[] = [
		{
			title: "Staff",
			items: [
				{ key: "tasks", label: "Tasks", icon: ClipboardList, to: { name: "tasks" } },
				{ key: "projects", label: "Projects", icon: FolderKanban, to: { name: "projects" } },
				{ key: "announcements", label: "Announcements", icon: Megaphone, to: { name: "announcements" } },
				{ key: "ideas", label: "Suggestions & Ideas", icon: Lightbulb, to: { name: "suggestions" } },
				{ key: "feedback", label: "My feedback", icon: MessageSquareHeart, to: { name: "feedback" } },
				{ key: "todos", label: "To-do", icon: ListTodo, to: { name: "todos" } },
			],
		},
	]
	// street duty: only for employees mapped to it, and management
	if (duty?.member || duty?.manage || roles.management) {
		groups[0].items.unshift({ key: "duty", label: "Street duty", icon: ShieldCheck, to: { name: "duty" } })
	}
	// staff can be assigned issues too; management has this in the Helpdesk group instead
	if (!roles.management) {
		groups[0].items.unshift({ key: "assigned", label: "Assigned to me", icon: UserCheck, to: { name: "issues", query: { view: "assigned" } } })
	}
	if (roles.management) {
		groups.push({
			title: "Management",
			items: [
				{ key: "ideas-review", label: "Suggestions review", icon: BarChart3, to: { name: "suggestion-review" } },
				{ key: "announcements-manage", label: "Announcements management", icon: Settings2, to: { name: "announcement-manage" } },
				{ key: "satisfaction", label: "Satisfaction analytics", icon: Smile, to: { name: "satisfaction" } },
			],
		})
	}
	return groups
}

/** Desktop sidebar: helpdesk items first, then the grouped menu. */
export function navFor(roles: Boot["roles"], duty?: Boot["duty"]): NavGroup[] {
	const items: NavItem[] = [
		{ key: "home", label: "Home", icon: Home, to: { name: "home" } },
		{ key: "mine", label: "My issues", icon: Inbox, to: { name: "issues", query: { view: "mine" } } },
	]
	if (roles.management) {
		items.push({ key: "all", label: "All issues", icon: ListChecks, to: { name: "issues", query: { view: "all" } } })
		items.push({ key: "assigned", label: "Assigned to me", icon: UserCheck, to: { name: "issues", query: { view: "assigned" } } })
	}
	return [{ title: "Helpdesk", items }, ...menuFor(roles, duty)]
}
