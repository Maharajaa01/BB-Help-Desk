<script setup lang="ts">
import { ArrowLeft, CalendarDays, CheckCircle2, CircleDot, ClipboardList, FolderKanban, Hourglass, Inbox, Lightbulb, Pencil, Plus, Trash2 } from "lucide-vue-next"
import { computed, onMounted, ref, watch } from "vue"
import { useRoute, useRouter } from "vue-router"

import { listSuggestions } from "@/api/engagement"
import type { SuggestionCard } from "@/api/engagement"
import { listIssues, listTasks } from "@/api/helpdesk"
import { getProject, removeProject } from "@/api/projects"
import type { IssueRow, Project, Task } from "@/api/types"
import IssueListItem from "@/components/IssueListItem.vue"
import ProjectFormSheet from "@/components/ProjectFormSheet.vue"
import SuggestionCardItem from "@/components/SuggestionCard.vue"
import AppButton from "@/components/ui/AppButton.vue"
import EmptyState from "@/components/ui/EmptyState.vue"
import SegmentedControl from "@/components/ui/SegmentedControl.vue"
import SkeletonBlock from "@/components/ui/SkeletonBlock.vue"
import UserAvatar from "@/components/ui/UserAvatar.vue"
import { formatDate } from "@/lib/format"
import { PROJECT_STATUS_BADGE } from "@/lib/projects"
import { useConfirm } from "@/stores/confirm"
import { useProjects } from "@/stores/projects"
import { useSession } from "@/stores/session"
import { useToasts } from "@/stores/toast"

const props = defineProps<{ name: string }>()
type Tab = "issues" | "ideas" | "tasks"

const route = useRoute()
const router = useRouter()
const session = useSession()
const toasts = useToasts()
const confirm = useConfirm()
const projects = useProjects()

const project = ref<Project | null>(null)
const error = ref("")
const tab = computed<Tab>({
	get: () => (["ideas", "tasks"].includes(String(route.query.tab)) ? (route.query.tab as Tab) : "issues"),
	// a status picked on one tab means nothing on another, so switching tabs clears it
	set: (v) => router.replace({ query: { ...route.query, tab: v === "issues" ? undefined : v, status: undefined } }),
})

// Status filter per tab. The first option of each list is the default (kept out of the URL).
const STATUS_OPTIONS: Record<Tab, { value: string; label: string }[]> = {
	issues: [
		{ value: "", label: "All" },
		{ value: "open", label: "Open" },
		{ value: "awaiting", label: "Awaiting review" },
		{ value: "resolved", label: "Resolved" },
	],
	ideas: [
		{ value: "", label: "All" },
		{ value: "new", label: "New" },
		{ value: "selected", label: "Selected" },
		{ value: "used", label: "Ideas used" },
		{ value: "rejected", label: "Rejected" },
		{ value: "Closed", label: "Closed" },
	],
	tasks: [
		{ value: "active", label: "Open" },
		{ value: "Pending", label: "Pending" },
		{ value: "In Progress", label: "In progress" },
		{ value: "Awaiting Closure", label: "Awaiting closure" },
		{ value: "completed", label: "Completed" },
		{ value: "all", label: "All" },
	],
}
const statusOptions = computed(() => STATUS_OPTIONS[tab.value])
const status = computed<string>({
	get: () => {
		const opts = statusOptions.value
		const v = String(route.query.status ?? "")
		return opts.some((o) => o.value === v) ? v : opts[0].value
	},
	set: (v) => router.replace({ query: { ...route.query, status: v === statusOptions.value[0].value ? undefined : v } }),
})
const statusLabel = computed(() => statusOptions.value.find((o) => o.value === status.value)?.label.toLowerCase() ?? "")
const filtered = computed(() => status.value !== statusOptions.value[0].value)

const issues = ref<IssueRow[] | null>(null)
const ideas = ref<SuggestionCard[] | null>(null)
const tasks = ref<Task[] | null>(null)
const listError = ref("")

async function loadProject() {
	error.value = ""
	try {
		project.value = await getProject(props.name)
	} catch (e) {
		error.value = (e as Error).message
	}
}
async function loadList() {
	listError.value = ""
	try {
		if (tab.value === "issues") {
			issues.value = null
			// "all" is still limited by the issue rules: staff get their own and the ones assigned to them
			const res = await listIssues({ view: "all", project: props.name, status: status.value || undefined, page_length: 100 })
			issues.value = res.rows
		} else if (tab.value === "ideas") {
			ideas.value = null
			ideas.value = (await listSuggestions({ project: props.name, status: status.value || undefined, page_length: 50 })).rows
		} else {
			tasks.value = null
			tasks.value = (await listTasks("project", status.value as Parameters<typeof listTasks>[1], undefined, undefined, props.name)).rows
		}
	} catch (e) {
		listError.value = (e as Error).message
	}
}
// tab and status change together on a tab switch; one load per route change
watch([tab, status], loadList)
watch(
	() => props.name,
	() => {
		loadProject()
		loadList()
	},
)
onMounted(() => {
	loadProject()
	loadList()
})

const tabOptions = computed(() => [
	{ value: "issues" as const, label: "Issues", count: project.value?.counts.issues.total },
	{ value: "ideas" as const, label: "Ideas", count: project.value?.counts.ideas.total },
	{ value: "tasks" as const, label: "Tasks", count: project.value?.counts.tasks.total },
])

// Issue counts by status group; a card opens the issues tab filtered to that group
const issueCards = computed(() => {
	const g = project.value?.counts.issues.groups
	return [
		{ value: "open", label: "Open", count: g?.open ?? 0, icon: CircleDot, tone: "bg-sky-50 text-sky-700" },
		{ value: "awaiting", label: "Awaiting review", count: g?.awaiting ?? 0, icon: Hourglass, tone: "bg-amber-50 text-amber-700" },
		{ value: "resolved", label: "Resolved", count: g?.resolved ?? 0, icon: CheckCircle2, tone: "bg-emerald-50 text-emerald-700" },
	]
})
function showIssues(group: string) {
	const same = tab.value === "issues" && status.value === group
	router.replace({ query: { ...route.query, tab: undefined, status: same ? undefined : group } })
}

const editing = ref(false)
function saved(p: Project) {
	editing.value = false
	project.value = p
}
async function remove() {
	if (!project.value) return
	const ok = await confirm.ask({
		title: `Delete ${project.value.project_name}?`,
		body: "Only possible while no issue, idea or task is mapped to it.",
		confirmLabel: "Delete",
		tone: "danger",
	})
	if (!ok) return
	try {
		await removeProject(project.value.name)
		toasts.success("Project deleted")
		projects.refresh()
		router.replace({ name: "projects" })
	} catch (e) {
		toasts.error("Could not delete the project", (e as Error).message)
	}
}
const active = computed(() => project.value?.status === "Active")
</script>

<template>
	<div class="mx-auto max-w-3xl space-y-4">
		<RouterLink :to="{ name: 'projects' }" class="hidden items-center gap-1 text-[13px] font-medium text-ink-500 hover:text-ink-800 lg:inline-flex">
			<ArrowLeft class="h-4 w-4" /> Projects
		</RouterLink>

		<div v-if="error" class="card">
			<EmptyState :icon="FolderKanban" title="Could not open this project" :body="error">
				<AppButton variant="secondary" size="sm" @click="router.replace({ name: 'projects' })">All projects</AppButton>
			</EmptyState>
		</div>
		<SkeletonBlock v-else-if="!project" class="h-40 rounded-2xl" />
		<template v-else>
			<header class="card p-5 sm:p-6">
				<div class="flex items-start gap-3">
					<span class="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl bg-sky-50 text-sky-700"><FolderKanban class="h-6 w-6" /></span>
					<div class="min-w-0 flex-1">
						<p class="flex flex-wrap items-center gap-2 text-xs text-ink-500">
							<span class="font-mono">{{ project.name }}</span>
							<span class="rounded-full px-2 py-0.5 font-medium ring-1 ring-inset" :class="PROJECT_STATUS_BADGE[project.status]">{{ project.status }}</span>
						</p>
						<h1 class="mt-1 text-xl font-semibold leading-snug tracking-tight text-ink-900 sm:text-2xl">{{ project.project_name }}</h1>
					</div>
					<div class="flex shrink-0 gap-1">
						<button v-if="project.can_edit" type="button" class="flex h-9 w-9 items-center justify-center rounded-lg text-ink-500 hover:bg-ink-100" aria-label="Edit project" @click="editing = true">
							<Pencil class="h-4 w-4" />
						</button>
						<button v-if="project.can_delete" type="button" class="flex h-9 w-9 items-center justify-center rounded-lg text-ink-400 hover:bg-red-50 hover:text-red-600" aria-label="Delete project" @click="remove">
							<Trash2 class="h-4 w-4" />
						</button>
					</div>
				</div>
				<p v-if="project.description" class="mt-3 whitespace-pre-wrap text-[14px] leading-relaxed text-ink-700">{{ project.description }}</p>
				<div class="mt-3 flex flex-wrap items-center gap-x-4 gap-y-2 text-[13px] text-ink-600">
					<span v-if="project.start_date || project.end_date" class="inline-flex items-center gap-1.5" :class="project.overdue && 'text-red-600'">
						<CalendarDays class="h-4 w-4" />
						<template v-if="project.start_date">{{ formatDate(project.start_date) }}</template>
						<template v-if="project.start_date && project.end_date"> – </template>
						<template v-if="project.end_date">{{ project.overdue ? "overdue since " : project.start_date ? "" : "ends " }}{{ formatDate(project.end_date) }}</template>
					</span>
					<span v-if="project.created_by" class="inline-flex items-center gap-1.5">
						<UserAvatar :name="project.created_by.name" size="sm" /> Created by {{ project.created_by.name }}
					</span>
				</div>
				<div v-if="active" class="mt-4 flex flex-wrap gap-2">
					<AppButton size="sm" variant="secondary" @click="router.push({ name: 'new', query: { project: project.name } })"><Inbox class="h-4 w-4" /> Report an issue</AppButton>
					<AppButton size="sm" variant="secondary" @click="router.push({ name: 'suggestion-new', query: { project: project.name } })"><Lightbulb class="h-4 w-4" /> Share an idea</AppButton>
					<AppButton size="sm" variant="secondary" @click="router.push({ name: 'tasks', query: { new: '1', project: project.name } })"><Plus class="h-4 w-4" /> Add a task</AppButton>
				</div>
				<p v-else class="mt-4 text-[13px] text-ink-500">This project is {{ project.status.toLowerCase() }}; new issues, ideas and tasks can't be added to it.</p>
			</header>

			<div class="grid grid-cols-3 gap-2 sm:gap-3">
				<button
					v-for="c in issueCards"
					:key="c.value"
					type="button"
					class="card flex flex-col items-start gap-2 p-3 text-left transition hover:ring-2 hover:ring-brand-200 sm:flex-row sm:items-center sm:gap-3 sm:p-4"
					:class="tab === 'issues' && status === c.value && 'ring-2 ring-brand-400'"
					:aria-pressed="tab === 'issues' && status === c.value"
					@click="showIssues(c.value)"
				>
					<span class="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg" :class="c.tone"><component :is="c.icon" class="h-5 w-5" /></span>
					<span class="min-w-0">
						<span class="block text-xl font-semibold leading-none tabular-nums text-ink-900">{{ c.count }}</span>
						<span class="mt-1 block text-xs font-medium text-ink-500">{{ c.label }}</span>
					</span>
				</button>
			</div>

			<div class="space-y-2">
				<SegmentedControl v-model="tab" :options="tabOptions" label="Show" />
				<div class="flex items-center gap-2">
					<span class="shrink-0 text-[13px] font-medium text-ink-500">Status</span>
					<SegmentedControl v-model="status" :options="statusOptions" label="Filter by status" />
				</div>
			</div>

			<div v-if="listError" class="card">
				<EmptyState title="Could not load the list" :body="listError">
					<AppButton variant="secondary" size="sm" @click="loadList">Try again</AppButton>
				</EmptyState>
			</div>

			<template v-else-if="tab === 'issues'">
				<SkeletonBlock v-if="!issues" class="h-40 rounded-2xl" />
				<div v-else-if="!issues.length" class="card"><EmptyState :icon="Inbox" :title="filtered ? `No ${statusLabel} issues in this project` : 'No issues in this project'" body="Issues you can see that are mapped to this project show here." /></div>
				<div v-else class="card divide-y divide-ink-100 overflow-hidden">
					<IssueListItem v-for="i in issues" :key="i.name" :issue="i" :management="session.roles.management" show-reporter />
				</div>
			</template>

			<template v-else-if="tab === 'ideas'">
				<SkeletonBlock v-if="!ideas" class="h-40 rounded-2xl" />
				<div v-else-if="!ideas.length" class="card"><EmptyState :icon="Lightbulb" :title="filtered ? `No ${statusLabel} ideas in this project` : 'No ideas in this project'" /></div>
				<div v-else class="space-y-2.5">
					<SuggestionCardItem v-for="s in ideas" :key="s.name" :s="s" />
				</div>
			</template>

			<template v-else>
				<SkeletonBlock v-if="!tasks" class="h-40 rounded-2xl" />
				<div v-else-if="!tasks.length" class="card">
					<EmptyState :icon="ClipboardList" :title="status === 'all' ? 'No tasks in this project' : `No ${statusLabel} tasks in this project`" :body="session.roles.management ? undefined : 'You see the tasks you work on or gave.'" />
				</div>
				<ul v-else class="card divide-y divide-ink-100 overflow-hidden">
					<li v-for="t in tasks" :key="t.name" class="flex items-start gap-3 px-4 py-3">
						<UserAvatar :name="t.assigned_to.name" :photo="t.assigned_to.photo" size="sm" />
						<div class="min-w-0 flex-1">
							<p class="whitespace-pre-wrap break-words text-[14px] font-medium text-ink-900" :class="t.status === 'Completed' && 'text-ink-500 line-through'">{{ t.title }}</p>
							<p class="mt-0.5 text-xs text-ink-500">
								{{ t.mine ? "You" : t.assigned_to.name || t.assigned_to.user }}
								<template v-if="t.assigned_by && !t.own"> · given by {{ t.assigned_by.name || t.assigned_by.user }}</template>
							</p>
						</div>
						<div class="shrink-0 text-right text-xs">
							<p class="font-medium text-ink-700">{{ t.status }}</p>
							<p v-if="t.due_date && t.status !== 'Completed'" :class="t.overdue ? 'font-medium text-red-600' : 'text-ink-500'">
								{{ t.overdue ? "Overdue" : "Due" }} {{ formatDate(t.due_date) }}
							</p>
						</div>
					</li>
				</ul>
				<p class="text-center text-xs text-ink-500">
					To update a task, open
					<RouterLink :to="{ name: 'tasks' }" class="font-medium text-brand-700 hover:underline">Tasks</RouterLink>.
				</p>
			</template>
		</template>

		<ProjectFormSheet :open="editing" :project="project" @close="editing = false" @saved="saved" />
	</div>
</template>
