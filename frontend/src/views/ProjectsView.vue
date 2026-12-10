<script setup lang="ts">
import { CalendarDays, ChevronRight, ClipboardList, FolderKanban, Inbox, Lightbulb, Plus, Search } from "lucide-vue-next"
import { computed, onMounted, ref, watch } from "vue"
import { useRoute, useRouter } from "vue-router"

import { listProjects } from "@/api/projects"
import type { Project, ProjectList, ProjectStatus } from "@/api/types"
import ProjectFormSheet from "@/components/ProjectFormSheet.vue"
import PullIndicator from "@/components/PullIndicator.vue"
import AppButton from "@/components/ui/AppButton.vue"
import EmptyState from "@/components/ui/EmptyState.vue"
import SegmentedControl from "@/components/ui/SegmentedControl.vue"
import SkeletonBlock from "@/components/ui/SkeletonBlock.vue"
import { usePullToRefresh } from "@/composables/usePullToRefresh"
import { formatDate } from "@/lib/format"
import { PROJECT_STATUS_BADGE } from "@/lib/projects"

const route = useRoute()
const router = useRouter()

const status = computed<ProjectStatus>({
	get: () => (["Active", "On Hold", "Completed"].includes(String(route.query.status)) ? (route.query.status as ProjectStatus) : "Active"),
	set: (v) => router.replace({ query: { ...route.query, status: v === "Active" ? undefined : v } }),
})
const search = ref("")
const data = ref<ProjectList | null>(null)
const error = ref("")

async function load() {
	error.value = ""
	try {
		data.value = await listProjects(status.value, search.value.trim())
	} catch (e) {
		error.value = (e as Error).message
	}
}
let t = 0
watch(search, () => {
	window.clearTimeout(t)
	t = window.setTimeout(load, 300)
})
watch(status, () => {
	data.value = null
	load()
})
onMounted(load)
const ptr = usePullToRefresh(load)

const statusOptions = computed(() =>
	(["Active", "On Hold", "Completed"] as ProjectStatus[]).map((s) => ({ value: s, label: s, count: data.value?.by_status[s] })),
)

const sheet = ref(false)
function created(p: Project) {
	sheet.value = false
	router.push({ name: "project", params: { name: p.name } })
}
</script>

<template>
	<div class="space-y-4">
		<PullIndicator :distance="ptr.distance.value" :refreshing="ptr.refreshing.value" :threshold="ptr.threshold" />
		<div class="flex flex-wrap items-center justify-between gap-3">
			<div>
				<h1 class="page-title">Projects</h1>
				<p class="mt-0.5 text-[13px] text-ink-500">Issues, ideas and tasks grouped by project.</p>
			</div>
			<AppButton v-if="data?.can_create" class="shrink-0" @click="sheet = true"><Plus class="h-4 w-4" /> New project</AppButton>
		</div>

		<div class="flex flex-wrap items-center gap-3">
			<SegmentedControl v-model="status" :options="statusOptions" label="Status" />
			<label class="relative min-w-[12rem] flex-1">
				<Search class="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-400" aria-hidden="true" />
				<input v-model="search" type="search" class="input pl-9" placeholder="Search projects" aria-label="Search projects" />
			</label>
		</div>

		<div v-if="error" class="card">
			<EmptyState :icon="FolderKanban" title="Could not load the projects" :body="error">
				<AppButton variant="secondary" size="sm" @click="load">Try again</AppButton>
			</EmptyState>
		</div>
		<div v-else-if="!data" class="grid gap-3 sm:grid-cols-2">
			<SkeletonBlock v-for="i in 4" :key="i" class="h-32 rounded-2xl" />
		</div>
		<div v-else-if="!data.rows.length" class="card">
			<EmptyState
				:icon="FolderKanban"
				:title="search ? 'No matching projects' : `No ${status.toLowerCase()} projects`"
				:body="data.can_create ? 'Create a project, then map issues, ideas and tasks to it.' : 'Your managers create projects; you can then pick one when reporting an issue, sharing an idea or adding a task.'"
			>
				<AppButton v-if="data.can_create && !search" size="sm" @click="sheet = true"><Plus class="h-4 w-4" /> New project</AppButton>
			</EmptyState>
		</div>
		<ul v-else class="grid gap-3 sm:grid-cols-2">
			<li v-for="p in data.rows" :key="p.name">
				<RouterLink :to="{ name: 'project', params: { name: p.name } }" class="card group flex h-full flex-col p-4 transition hover:border-ink-300 active:scale-[.99]">
					<div class="flex items-start gap-2">
						<span class="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-sky-50 text-sky-700"><FolderKanban class="h-5 w-5" /></span>
						<div class="min-w-0 flex-1">
							<p class="truncate text-[15px] font-semibold text-ink-900 group-hover:text-brand-700">{{ p.project_name }}</p>
							<p class="mt-0.5 flex flex-wrap items-center gap-x-2 text-xs text-ink-500">
								<span class="font-mono">{{ p.name }}</span>
								<span v-if="p.end_date" class="inline-flex items-center gap-1" :class="p.overdue && 'font-medium text-red-600'">
									<CalendarDays class="h-3 w-3" /> {{ p.overdue ? "Overdue · " : "Ends " }}{{ formatDate(p.end_date) }}
								</span>
							</p>
						</div>
						<span v-if="p.status !== 'Active'" class="shrink-0 rounded-full px-2 py-0.5 text-xs font-medium ring-1 ring-inset" :class="PROJECT_STATUS_BADGE[p.status]">{{ p.status }}</span>
						<ChevronRight class="h-4 w-4 shrink-0 text-ink-300" />
					</div>
					<p v-if="p.description" class="mt-2 line-clamp-2 text-[13px] text-ink-600">{{ p.description }}</p>
					<div class="mt-auto grid grid-cols-3 gap-2 pt-3 text-center">
						<div v-for="c in [
							{ k: 'issues', label: 'Issues', icon: Inbox },
							{ k: 'ideas', label: 'Ideas', icon: Lightbulb },
							{ k: 'tasks', label: 'Tasks', icon: ClipboardList },
						] as const" :key="c.k" class="rounded-xl bg-ink-50 px-2 py-2">
							<p class="flex items-center justify-center gap-1 text-[11px] text-ink-500"><component :is="c.icon" class="h-3 w-3" />{{ c.label }}</p>
							<p class="text-[15px] font-semibold tabular-nums text-ink-900">{{ p.counts[c.k].total }}</p>
							<p class="text-[11px] text-ink-500">{{ p.counts[c.k].open }} open</p>
						</div>
					</div>
				</RouterLink>
			</li>
		</ul>

		<ProjectFormSheet :open="sheet" @close="sheet = false" @saved="created" />
	</div>
</template>
