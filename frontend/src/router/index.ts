import { createRouter, createWebHistory } from "vue-router"

import { useSession } from "@/stores/session"

declare module "vue-router" {
	interface RouteMeta {
		title?: string
		/** sign-in page: no app shell, no boot data */
		public?: boolean
		/** sub-pages: mobile shows a back button and hides the bottom tab bar */
		sub?: boolean
		backTo?: string
		/** management-only screen (the server enforces it too; this only avoids a dead end) */
		management?: boolean
		/** street duty: mapped employees and management only */
		duty?: boolean
	}
}

export const router = createRouter({
	history: createWebHistory("/bbhelp/"),
	scrollBehavior: (_to, _from, saved) => saved ?? { top: 0 },
	routes: [
		{ path: "/login", name: "login", component: () => import("@/views/LoginView.vue"), meta: { title: "Sign in", public: true } },
		{ path: "/", name: "home", component: () => import("@/views/HomeView.vue"), meta: { title: "Home" } },
		{
			path: "/new",
			name: "new",
			// ideas are suggestions now (votable); keep old "Share an idea" links working
			beforeEnter: (to) => (to.query.mode === "idea" ? { name: "suggestion-new" } : true),
			component: () => import("@/views/NewIssueView.vue"),
			meta: { title: "New report", sub: true, backTo: "home" },
		},
		{ path: "/issues", name: "issues", component: () => import("@/views/IssueListView.vue"), meta: { title: "Issues" } },
		{
			path: "/issues/:name",
			name: "issue",
			component: () => import("@/views/IssueDetailView.vue"),
			props: true,
			meta: { title: "Issue", sub: true, backTo: "issues" },
		},
		{ path: "/more", name: "more", component: () => import("@/views/MoreView.vue"), meta: { title: "More" } },
		{ path: "/suggestions", name: "suggestions", component: () => import("@/views/SuggestionListView.vue"), meta: { title: "Suggestions & Ideas" } },
		{
			path: "/suggestions/new",
			name: "suggestion-new",
			component: () => import("@/views/SuggestionNewView.vue"),
			meta: { title: "Share an idea", sub: true, backTo: "suggestions" },
		},
		{
			path: "/suggestions/review",
			name: "suggestion-review",
			component: () => import("@/views/SuggestionDashboardView.vue"),
			meta: { title: "Suggestions review", management: true },
		},
		{
			path: "/suggestions/:name",
			name: "suggestion",
			component: () => import("@/views/SuggestionDetailView.vue"),
			props: true,
			meta: { title: "Idea", sub: true, backTo: "suggestions" },
		},
		{ path: "/announcements", name: "announcements", component: () => import("@/views/AnnouncementFeedView.vue"), meta: { title: "Announcements" } },
		{
			path: "/announcements/manage",
			name: "announcement-manage",
			component: () => import("@/views/AnnouncementManageView.vue"),
			meta: { title: "Manage announcements", management: true },
		},
		{
			path: "/announcements/report",
			name: "announcement-report",
			component: () => import("@/views/AnnouncementReportView.vue"),
			meta: { title: "Acknowledgement report", management: true },
		},
		{
			path: "/announcements/new",
			name: "announcement-new",
			component: () => import("@/views/AnnouncementEditView.vue"),
			meta: { title: "New announcement", sub: true, backTo: "announcement-manage", management: true },
		},
		{
			path: "/announcements/:name/edit",
			name: "announcement-edit",
			component: () => import("@/views/AnnouncementEditView.vue"),
			props: true,
			meta: { title: "Edit announcement", sub: true, backTo: "announcement-manage", management: true },
		},
		{
			path: "/announcements/:name",
			name: "announcement",
			component: () => import("@/views/AnnouncementDetailView.vue"),
			props: true,
			meta: { title: "Announcement", sub: true, backTo: "announcements" },
		},
		{ path: "/satisfaction", name: "satisfaction", component: () => import("@/views/SatisfactionView.vue"), meta: { title: "Satisfaction analytics", management: true } },
		{ path: "/feedback", name: "feedback", component: () => import("@/views/MyFeedbackView.vue"), meta: { title: "My feedback" } },
		{ path: "/tasks", name: "tasks", component: () => import("@/views/TasksView.vue"), meta: { title: "Tasks" } },
		{ path: "/projects", name: "projects", component: () => import("@/views/ProjectsView.vue"), meta: { title: "Projects" } },
		{
			path: "/projects/:name",
			name: "project",
			component: () => import("@/views/ProjectDetailView.vue"),
			props: true,
			meta: { title: "Project", sub: true, backTo: "projects" },
		},
		{ path: "/duty", name: "duty", component: () => import("@/views/DutyView.vue"), meta: { title: "Street duty", duty: true } },
		{
			path: "/duty/settings",
			name: "duty-settings",
			component: () => import("@/views/DutySettingsView.vue"),
			meta: { title: "Duty settings", sub: true, backTo: "duty", management: true },
		},
		{
			path: "/duty/report",
			name: "duty-report",
			component: () => import("@/views/DutyReportView.vue"),
			meta: { title: "Duty report", sub: true, backTo: "duty", management: true },
		},
		{ path: "/todos", name: "todos", component: () => import("@/views/TodoView.vue"), meta: { title: "To-do" } },
		{ path: "/me", name: "me", component: () => import("@/views/ProfileView.vue"), meta: { title: "Profile" } },
		{ path: "/:pathMatch(.*)*", name: "not-found", component: () => import("@/views/NotFoundView.vue"), meta: { title: "Not found" } },
	],
})

const isGuest = () => window.bbhelp_guest === 1

router.beforeEach(async (to) => {
	if (isGuest() && !to.meta.public) {
		return { name: "login", query: to.fullPath !== "/" ? { redirect: to.fullPath } : {} }
	}
	if (!isGuest() && to.name === "login") return { name: "home" }
	if (to.meta.duty) {
		const session = useSession()
		if (!session.boot && !session.error) await session.load()
		const d = session.boot?.duty
		if (session.boot && !(d?.member || d?.manage)) return { name: "home" }
	}
	if (to.meta.management) {
		// the server refuses these screens' data for staff; don't even open them
		const session = useSession()
		if (!session.boot && !session.error) await session.load()
		if (session.boot && !session.roles.management) return { name: "home" }
	}
	return true
})

router.afterEach((to) => {
	document.title = `${to.meta.title ?? "BB Helpdesk"} · BB Helpdesk`
})
