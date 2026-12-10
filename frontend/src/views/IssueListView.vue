<script setup lang="ts">
import { ChevronLeft, ChevronRight, Clock, Inbox, Lock, Plus, Search, SearchX } from "lucide-vue-next"
import { computed, onBeforeUnmount, ref, watch } from "vue"
import { useRoute, useRouter } from "vue-router"

import { listIssues } from "@/api/helpdesk"
import type { IssueList, IssueView } from "@/api/types"
import IssueListItem from "@/components/IssueListItem.vue"
import PullIndicator from "@/components/PullIndicator.vue"
import AppButton from "@/components/ui/AppButton.vue"
import EmptyState from "@/components/ui/EmptyState.vue"
import PriorityBadge from "@/components/ui/PriorityBadge.vue"
import SegmentedControl from "@/components/ui/SegmentedControl.vue"
import SkeletonBlock from "@/components/ui/SkeletonBlock.vue"
import StatusBadge from "@/components/ui/StatusBadge.vue"
import UserAvatar from "@/components/ui/UserAvatar.vue"
import { usePullToRefresh } from "@/composables/usePullToRefresh"
import { appIcon } from "@/lib/apps"
import { formatDateTime, timeAgo } from "@/lib/format"
import { useSession } from "@/stores/session"

const PAGE = 20
const route = useRoute()
const router = useRouter()
const session = useSession()

const VIEWS: Record<IssueView, string> = { mine: "My issues", all: "All issues", assigned: "Assigned to me" }
const view = computed<IssueView>(() => {
	const v = String(route.query.view || "mine") as IssueView
	if (v === "all" && !session.roles.management) return "mine"
	return v in VIEWS ? v : "mine"
})
const management = computed(() => session.roles.management && view.value !== "mine")

const status = computed({
	get: () => String(route.query.status || ""),
	set: (v: string) => update({ status: v || undefined, page: undefined }),
})
const priority = computed({
	get: () => String(route.query.priority || ""),
	set: (v: string) => update({ priority: v || undefined, page: undefined }),
})
// Report App Issue filters
const kind = computed(() => (route.query.kind === "app" ? "app" : undefined))
const appName = computed({
	get: () => String(route.query.app || ""),
	set: (v: string) => update({ app: v || undefined, page: undefined }),
})
const requestType = computed({
	get: () => String(route.query.request_type || ""),
	set: (v: string) => update({ request_type: v || undefined, page: undefined }),
})
const apps = session.boot?.options?.apps ?? []
const page = computed(() => Math.max(1, Number(route.query.page) || 1))
const search = ref(String(route.query.q || ""))

const data = ref<IssueList | null>(null)
const loading = ref(false)
const error = ref("")
let controller: AbortController | null = null
let debounce = 0

function update(patch: Record<string, string | undefined>) {
	router.replace({ query: { ...route.query, ...patch } })
}

watch(search, (q) => {
	window.clearTimeout(debounce)
	debounce = window.setTimeout(() => update({ q: q.trim() || undefined, page: undefined }), 300)
})

async function load() {
	controller?.abort()
	controller = new AbortController()
	loading.value = true
	error.value = ""
	try {
		data.value = await listIssues(
			{
				view: view.value,
				status: status.value || undefined,
				priority: priority.value || undefined,
				kind: kind.value,
				app_name: appName.value || undefined,
				request_type: requestType.value || undefined,
				search: String(route.query.q || "") || undefined,
				start: (page.value - 1) * PAGE,
				page_length: PAGE,
			},
			controller.signal,
		)
	} catch (e) {
		if ((e as Error).name === "AbortError") return
		error.value = (e as Error).message
	} finally {
		loading.value = false
	}
}

watch(() => route.query, load, { immediate: true, deep: true })
onBeforeUnmount(() => {
	controller?.abort()
	window.clearTimeout(debounce)
})

const ptr = usePullToRefresh(load)
const ideas = computed(() => priority.value === "Idea / Feedback")

const range = computed(() => {
	if (!data.value?.total) return ""
	const from = data.value.start + 1
	const to = data.value.start + data.value.rows.length
	return `${from}–${to} of ${data.value.total}`
})
const pages = computed(() => Math.max(1, Math.ceil((data.value?.total ?? 0) / PAGE)))
const filtered = computed(() => !!(status.value || priority.value || route.query.q || appName.value || requestType.value))

// Staff see three simple groups; management filters by the exact workflow state.
const statusOptions = computed(() =>
	management.value && view.value !== "mine"
		? [
				{ value: "", label: "All" },
				{ value: "Received", label: "New" },
				{ value: "In Progress", label: "In progress" },
				{ value: "Solution Submitted", label: "Awaiting reporter" },
				{ value: "Reopened", label: "Reopened" },
				{ value: "Resolved", label: "Resolved" },
			]
		: [
				{ value: "", label: "All" },
				{ value: "open", label: "Open" },
				{ value: "awaiting", label: "Awaiting review" },
				{ value: "resolved", label: "Resolved" },
			],
)

function clearFilters() {
	search.value = ""
	router.replace({ query: { view: view.value, kind: kind.value } })
}
function open(name: string) {
	router.push({ name: "issue", params: { name } })
}
</script>

<template>
	<div class="space-y-4 sm:space-y-5">
		<PullIndicator :distance="ptr.distance.value" :refreshing="ptr.refreshing.value" :threshold="ptr.threshold" />

		<div class="flex flex-wrap items-end justify-between gap-3">
			<div>
				<h1 class="page-title">{{ kind ? (view === "mine" ? "My app issues" : "App issues & requests") : ideas ? (view === "mine" ? "My ideas" : "Ideas") : VIEWS[view] }}</h1>
				<p class="mt-1 text-[13px] text-ink-500">
					<template v-if="kind">Problems and feature requests for our apps, handled by the Software Developer.</template>
					<template v-else-if="ideas">Suggestions and feedback, reviewed every week.</template>
					<template v-else-if="view === 'mine'">Everything you've reported or suggested.</template>
					<template v-else-if="view === 'all'">All issues you are allowed to see.</template>
					<template v-else>Issues currently assigned to or shared with you.</template>
				</p>
			</div>
			<RouterLink :to="{ name: 'new', query: kind ? { mode: 'app' } : {} }" custom v-slot="{ navigate }">
				<AppButton class="hidden sm:inline-flex" @click="navigate"><Plus class="h-4 w-4" /> {{ kind ? "Report app issue" : "Report a problem" }}</AppButton>
			</RouterLink>
		</div>

		<div class="flex flex-col gap-2.5 sm:flex-row sm:items-center sm:justify-between">
			<SegmentedControl v-model="status" class="-mx-0.5" :options="statusOptions" label="Status" />
			<div class="flex gap-2">
				<div class="relative flex-1 sm:w-64">
					<Search class="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-400" aria-hidden="true" />
					<input
						v-model="search"
						type="search"
						class="input h-10 py-0 pl-9"
						:placeholder="management ? 'Search title, ID or name' : 'Search title or ID'"
						aria-label="Search issues"
					/>
				</div>
				<template v-if="kind">
					<select v-model="appName" class="input h-10 w-auto max-w-[11rem] py-0 pr-8" aria-label="App">
						<option value="">All apps</option>
						<option v-for="a in apps" :key="a" :value="a">{{ a }}</option>
					</select>
					<select v-model="requestType" class="input h-10 w-auto py-0 pr-8" aria-label="Request type">
						<option value="">Issues & features</option>
						<option value="Issue">Issues</option>
						<option value="Feature Request">Feature requests</option>
					</select>
				</template>
				<select v-else-if="!ideas" v-model="priority" class="input h-10 w-auto py-0 pr-8" aria-label="Priority">
					<option value="">Any priority</option>
					<option value="Urgent">Urgent</option>
					<option value="Normal">Normal</option>
					<option value="Idea / Feedback">Ideas</option>
				</select>
			</div>
		</div>

		<div class="card overflow-hidden">
			<!-- loading -->
			<div v-if="loading && !data" class="divide-y divide-ink-100" aria-busy="true">
				<div v-for="i in 6" :key="i" class="flex items-center gap-4 px-5 py-4">
					<SkeletonBlock class="h-4 w-20" />
					<SkeletonBlock class="h-4 flex-1" />
					<SkeletonBlock class="h-5 w-24 rounded-full" />
				</div>
			</div>

			<EmptyState v-else-if="error" :icon="Inbox" title="Could not load issues" :body="error">
				<AppButton variant="secondary" size="sm" @click="load">Try again</AppButton>
			</EmptyState>

			<EmptyState
				v-else-if="data && !data.rows.length && filtered"
				:icon="SearchX"
				title="No matching issues"
				body="Try a different search or clear the filters."
			>
				<AppButton variant="secondary" size="sm" @click="clearFilters">Clear filters</AppButton>
			</EmptyState>

			<EmptyState
				v-else-if="data && !data.rows.length"
				:icon="Inbox"
				:title="view === 'assigned' ? 'Nothing assigned to you' : 'No issues yet'"
				:body="view === 'mine' ? 'Problems and ideas you submit will appear here.' : 'New issues will appear here.'"
			/>

			<template v-else-if="data">
				<!-- desktop table -->
				<table class="hidden w-full table-fixed text-left md:table" :class="loading && 'opacity-60'">
					<colgroup>
						<col />
						<col class="w-[200px]" />
						<col v-if="management" class="w-[170px] xl:w-[190px]" />
						<col v-if="management" class="w-[150px] xl:w-[170px]" />
						<col class="w-[110px]" />
					</colgroup>
					<thead class="border-b border-ink-100 bg-ink-25 text-xs font-medium text-ink-500">
						<tr>
							<th scope="col" class="px-5 py-2.5 font-medium">Issue</th>
							<th scope="col" class="px-3 py-2.5 font-medium">Status</th>
							<th v-if="management" scope="col" class="px-3 py-2.5 font-medium">Reported by</th>
							<th v-if="management" scope="col" class="px-3 py-2.5 font-medium">Assigned</th>
							<th scope="col" class="px-5 py-2.5 text-right font-medium">Created</th>
						</tr>
					</thead>
					<tbody class="divide-y divide-ink-100">
						<tr
							v-for="row in data.rows"
							:key="row.name"
							class="cursor-pointer transition hover:bg-ink-50"
							@click="open(row.name)"
						>
							<td class="max-w-0 px-5 py-3">
								<div class="flex items-center gap-2 whitespace-nowrap text-xs text-ink-500">
									<span class="font-mono">{{ row.name }}</span>
									<span aria-hidden="true">·</span>
									<template v-if="row.app_name">
										<span class="inline-flex min-w-0 items-center gap-1 truncate text-indigo-700">
											<component :is="appIcon(row.app_name)" class="h-3 w-3 shrink-0" aria-hidden="true" />{{ row.app_name }} · {{ row.request_type }}
										</span>
									</template>
									<template v-else>
										<span>{{ row.issue_type }}</span>
										<Lock v-if="row.visibility !== 'Management Team'" class="h-3 w-3" aria-label="MD only" />
									</template>
								</div>
								<RouterLink
									:to="{ name: 'issue', params: { name: row.name } }"
									class="mt-0.5 block truncate text-[14px] font-medium text-ink-900 hover:text-brand-700"
									@click.stop
								>
									{{ row.subject }}
								</RouterLink>
							</td>
							<td class="px-3 py-3">
								<div class="flex flex-wrap items-center gap-1.5">
									<StatusBadge :status="row.status" :management="management" />
									<PriorityBadge :priority="row.priority" hide-normal />
									<span
										v-if="row.is_overdue"
										class="inline-flex items-center gap-1 rounded-full bg-red-50 px-2 py-0.5 text-xs font-medium text-red-700 ring-1 ring-inset ring-red-200"
									>
										<Clock class="h-3 w-3" /> Overdue
									</span>
								</div>
							</td>
							<td v-if="management" class="px-3 py-3">
								<span class="flex min-w-0 items-center gap-2 text-[13px] text-ink-700">
									<UserAvatar :name="row.employee_name" size="xs" /> <span class="truncate">{{ row.employee_name }}</span>
								</span>
							</td>
							<td v-if="management" class="px-3 py-3 text-[13px]">
								<span v-if="row.assigned_to_name" class="flex min-w-0 items-center gap-2 text-ink-700">
									<UserAvatar :name="row.assigned_to_name" size="xs" /> <span class="truncate">{{ row.assigned_to_name }}</span>
								</span>
								<span v-else class="text-ink-400">Unassigned</span>
							</td>
							<td class="whitespace-nowrap px-5 py-3 text-right text-[13px] text-ink-500" :title="formatDateTime(row.creation)">
								{{ timeAgo(row.creation) }}
							</td>
						</tr>
					</tbody>
				</table>

				<!-- mobile cards -->
				<div class="divide-y divide-ink-100 md:hidden" :class="loading && 'opacity-60'">
					<IssueListItem v-for="row in data.rows" :key="row.name" :issue="row" :management="management" :show-reporter="management" />
				</div>

				<div class="flex items-center justify-between border-t border-ink-100 px-5 py-3 text-[13px] text-ink-500">
					<span>{{ range }}</span>
					<div class="flex items-center gap-1">
						<AppButton
							variant="ghost"
							size="sm"
							:disabled="page <= 1 || loading"
							aria-label="Previous page"
							@click="update({ page: page > 2 ? String(page - 1) : undefined })"
						>
							<ChevronLeft class="h-4 w-4" />
						</AppButton>
						<span class="tabular-nums">{{ page }} / {{ pages }}</span>
						<AppButton
							variant="ghost"
							size="sm"
							:disabled="page >= pages || loading"
							aria-label="Next page"
							@click="update({ page: String(page + 1) })"
						>
							<ChevronRight class="h-4 w-4" />
						</AppButton>
					</div>
				</div>
			</template>
		</div>
	</div>
</template>
