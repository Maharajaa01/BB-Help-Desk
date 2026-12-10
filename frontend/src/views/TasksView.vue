<script setup lang="ts">
import { AlertTriangle, ArrowRight, BadgeCheck, CalendarDays, ChevronLeft, ChevronRight, ClipboardList, Phone, Plus, Trash2, Users } from "lucide-vue-next"
import { computed, nextTick, ref, watch } from "vue"
import { useRoute, useRouter } from "vue-router"

import { addTask, addTasks, designationPeople, listTasks, removeTask, setTaskStatus, taskBoard, taskPeople } from "@/api/helpdesk"
import type { Task, TaskAssignee, TaskCounts, TaskDesignation, TaskGivenBy, TaskMember, TaskPerson, TaskStatus } from "@/api/types"
import BulkPreview from "@/components/BulkPreview.vue"
import ProjectChip from "@/components/ProjectChip.vue"
import ProjectSelect from "@/components/ProjectSelect.vue"
import PullIndicator from "@/components/PullIndicator.vue"
import AppButton from "@/components/ui/AppButton.vue"
import BottomSheet from "@/components/ui/BottomSheet.vue"
import EmptyState from "@/components/ui/EmptyState.vue"
import SegmentedControl from "@/components/ui/SegmentedControl.vue"
import SkeletonBlock from "@/components/ui/SkeletonBlock.vue"
import PersonPhoto from "@/components/ui/PersonPhoto.vue"
import UserAvatar from "@/components/ui/UserAvatar.vue"
import { usePullToRefresh } from "@/composables/usePullToRefresh"
import { MAX_BULK_ITEMS, splitItems } from "@/lib/bulk"
import { formatDate, parseDate } from "@/lib/format"
import { useConfirm } from "@/stores/confirm"
import { useSession } from "@/stores/session"
import { useToasts } from "@/stores/toast"

type Tab = "designations" | "mine" | "given"
const session = useSession()
const route = useRoute()
const router = useRouter()
const toasts = useToasts()
const confirm = useConfirm()

const management = computed(() => session.roles.management)

// ------------------------------------------------------------ where we are (kept in the URL)
const tab = computed<Tab>(() => {
	const q = String(route.query.tab || "")
	// a task opened from a notification is looked up in "My tasks" first (see the watcher below)
	if (q === "mine" || route.query.task) return "mine"
	if (management.value && (q === "given" || q === "designations")) return q
	return management.value ? "designations" : "mine"
})
/** designation being looked at ("" = people without a designation); null = the designation board */
const dept = computed<string | null>(() => (tab.value === "designations" && typeof route.query.dept === "string" ? route.query.dept : null))
/** the employee being looked at inside a designation; null = the designation's people list */
const person = computed<string | null>(() => (dept.value !== null && typeof route.query.person === "string" && route.query.person ? route.query.person : null))
const showDone = computed(() => route.query.done === "1")

const tabModel = computed<Tab>({
	get: () => tab.value,
	set: (t) => router.replace({ query: { tab: t } }),
})
const doneModel = computed<"active" | "completed">({
	get: () => (showDone.value ? "completed" : "active"),
	set: (v) => router.replace({ query: { ...route.query, done: v === "completed" ? "1" : undefined } }),
})
function openDesignation(d: TaskDesignation) {
	router.push({ query: { tab: "designations", dept: d.designation } })
}
function openPerson(m: TaskMember) {
	router.push({ query: { tab: "designations", dept: dept.value ?? "", person: m.user } })
}
/** one level up: employee -> designation's people -> designation board */
function goBack() {
	const state = window.history.state as { back?: string | null } | null
	if (state?.back?.startsWith("/tasks")) router.back()
	else if (person.value) router.replace({ query: { tab: "designations", dept: dept.value ?? "" } })
	else router.replace({ query: { tab: "designations" } })
}

// ------------------------------------------------------------ data
const board = ref<TaskDesignation[] | null>(null)
const rows = ref<Task[] | null>(null)
const counts = ref<TaskCounts>({ mine: 0, given: 0, to_close: 0 })
const error = ref("")
const onBoard = computed(() => tab.value === "designations" && dept.value === null)
const onPeople = computed(() => dept.value !== null && person.value === null)
/** people of the designation on screen (also used for the employee page's header) */
const members = ref<TaskMember[] | null>(null)
const membersOf = ref<string | null>(null)

let seq = 0
async function load() {
	const mySeq = ++seq
	error.value = ""
	try {
		if (onBoard.value) {
			const res = await taskBoard()
			if (mySeq !== seq) return
			board.value = res.designations
			counts.value = res.counts
		} else if (onPeople.value) {
			const d = dept.value ?? ""
			const [res, b] = await Promise.all([designationPeople(d), taskBoard()])
			if (mySeq !== seq) return
			members.value = res.people
			membersOf.value = d
			counts.value = b.counts
		} else {
			const d = dept.value ?? ""
			// opened straight from a link: the header still wants the person's name and phone
			if (person.value && membersOf.value !== d) {
				designationPeople(d)
					.then((res) => {
						if (dept.value === d) {
							members.value = res.people
							membersOf.value = d
						}
					})
					.catch(() => {})
			}
			const res =
				tab.value === "designations"
					? await listTasks("designation", doneModel.value, d, person.value ?? undefined)
					: await listTasks(tab.value, doneModel.value)
			if (mySeq !== seq) return
			rows.value = res.rows
			counts.value = res.counts
		}
	} catch (e) {
		if (mySeq === seq) error.value = (e as Error).message
	}
}
watch(
	[tab, dept, person, showDone],
	() => {
		rows.value = null
		if (onPeople.value && membersOf.value !== dept.value) members.value = null
		load()
	},
	{ immediate: true },
)
const ptr = usePullToRefresh(load)

const tabs = computed(() => [
	...(management.value ? [{ value: "designations" as Tab, label: "Designations" }] : []),
	{ value: "mine" as Tab, label: "My tasks", count: counts.value.mine },
	...(management.value ? [{ value: "given" as Tab, label: "Given by me", count: counts.value.given }] : []),
])
const doneOptions = [
	{ value: "active" as const, label: "To do" },
	{ value: "completed" as const, label: "Completed" },
]

/** "TEACHER - BBA" -> "TEACHER": drop a company suffix every designation shares */
const suffix = computed(() => {
	const names = (board.value ?? []).map((d) => d.designation).filter(Boolean)
	if (dept.value) names.push(dept.value)
	const tails = new Set(names.map((n) => (n.includes(" - ") ? n.slice(n.lastIndexOf(" - ")) : "")))
	const only = tails.size === 1 ? [...tails][0] : ""
	return only
})
function deptLabel(name: string) {
	if (!name) return "No designation"
	return suffix.value && name.endsWith(suffix.value) ? name.slice(0, -suffix.value.length) : name
}
const totalActive = computed(() => (board.value ?? []).reduce((n, d) => n + d.active, 0))
const employeeCount = computed(() => (members.value ?? []).filter((m) => m.employee).length)
const deptTotals = computed(() =>
	(members.value ?? []).reduce((t, m) => ({ active: t.active + m.active, today: t.today + m.today_total }), { active: 0, today: 0 }),
)
/** the employee on screen: from the people list, else from their tasks */
const personInfo = computed<TaskPerson | null>(() => {
	if (!person.value) return null
	const m = members.value?.find((x) => x.user === person.value)
	if (m) return m
	const t = rows.value?.find((r) => r.assigned_to.user === person.value)
	return t ? t.assigned_to : { user: person.value, name: null, phone: null }
})
const personMeta = computed(() => members.value?.find((x) => x.user === person.value) ?? null)

// ------------------------------------------------------------ status + remove
const STATUS: { value: TaskStatus; label: string; on: string; badge: string }[] = [
	{ value: "Pending", label: "Pending", on: "bg-amber-500 text-white", badge: "bg-amber-50 text-amber-800 ring-amber-200" },
	{ value: "In Progress", label: "Working", on: "bg-sky-600 text-white", badge: "bg-sky-50 text-sky-800 ring-sky-200" },
	{ value: "Completed", label: "Done", on: "bg-emerald-600 text-white", badge: "bg-emerald-50 text-emerald-800 ring-emerald-200" },
]
const AWAITING_META = { value: "Awaiting Closure" as TaskStatus, label: "Waiting to close", on: "bg-violet-600 text-white", badge: "bg-violet-50 text-violet-800 ring-violet-200" }
const statusMeta = (s: TaskStatus) => (s === "Awaiting Closure" ? AWAITING_META : (STATUS.find((x) => x.value === s) ?? STATUS[0]))
/** the worker's "Done" on a manager's task shows as done-but-waiting */
function buttonOn(t: Task, s: TaskStatus) {
	if (t.status === s) return statusMeta(s).on
	return s === "Completed" && t.status === "Awaiting Closure" && !t.can_close ? AWAITING_META.on : ""
}
const giverName = (t: Task) => t.assigned_by?.name || "the manager"
const busy = ref(new Set<string>())

async function setStatus(t: Task, status: TaskStatus) {
	if (t.status === status || busy.value.has(t.name)) return
	// the worker of a manager's task cannot complete it: their "Done" waits for the manager
	if (status === "Completed" && !t.can_close) status = "Awaiting Closure"
	if (t.status === status) return
	busy.value.add(t.name)
	const before = t.status
	t.status = status
	try {
		const res = await setTaskStatus(t.name, status)
		t.status = res.status
		if (res.status === "Completed") {
			toasts.success(t.needs_closure && !t.mine ? "Task closed" : "Task completed", short(t.title))
			t.completed_at = new Date().toISOString()
		} else if (res.status === "Awaiting Closure") {
			toasts.success(`Sent to ${giverName(t)} to close`, short(t.title))
			t.submitted_at = new Date().toISOString()
		}
		// a task that no longer belongs in this list leaves it after the colour change is seen
		if ((res.status === "Completed") !== showDone.value) {
			window.setTimeout(() => {
				rows.value = rows.value?.filter((r) => r.name !== t.name) ?? null
			}, 500)
		}
		refreshCounts()
	} catch (e) {
		t.status = before
		toasts.error("Could not update the task", (e as Error).message)
	} finally {
		busy.value.delete(t.name)
	}
}
async function refreshCounts() {
	try {
		const d = dept.value
		// the employee page's pending / today numbers move with the task
		if (person.value && d !== null) {
			designationPeople(d)
				.then((res) => {
					if (dept.value === d) members.value = res.people
				})
				.catch(() => {})
		}
		counts.value = (await taskBoard()).counts
	} catch {
		/* counts refresh with the next load */
	}
}
async function remove(t: Task) {
	const ok = await confirm.ask({ title: "Remove this task?", body: t.title, confirmLabel: "Remove", tone: "danger" })
	if (!ok) return
	try {
		await removeTask(t.name)
		rows.value = rows.value?.filter((r) => r.name !== t.name) ?? null
		refreshCounts()
	} catch (e) {
		toasts.error("Could not remove the task", (e as Error).message)
	}
}
const short = (s: string) => (s.length > 60 ? s.slice(0, 60) + "…" : s)

const today = new Date(new Date().toDateString()).getTime()
function dueLabel(t: Task) {
	const d = parseDate(t.due_date)?.getTime()
	if (!d) return ""
	if (d === today) return "Due today"
	if (d === today + 86_400_000) return "Due tomorrow"
	return (t.overdue ? "Overdue · " : "Due ") + formatDate(t.due_date)
}

/** People shown on a row: who gave it, who is working on it. Your own name is left out of "My tasks". */
function peopleOf(t: Task): { label: string; person: TaskPerson }[] {
	const out: { label: string; person: TaskPerson }[] = []
	if (t.assigned_by && !t.own && tab.value !== "given") out.push({ label: "Assigned by", person: t.assigned_by })
	if (tab.value !== "mine" && !person.value) out.push({ label: "Working", person: t.assigned_to })
	return out
}

// ------------------------------------------------------------ who gave the task
const GIVEN_BY: { value: TaskGivenBy; label: string; chip: string }[] = [
	{ value: "Senior Manager", label: "Senior Manager", chip: "bg-violet-50 text-violet-800 ring-violet-200" },
	{ value: "Manager", label: "Manager", chip: "bg-sky-50 text-sky-800 ring-sky-200" },
	{ value: "MD", label: "MD", chip: "bg-rose-50 text-rose-800 ring-rose-200" },
	{ value: "Self", label: "Self", chip: "bg-ink-100 text-ink-700 ring-ink-200" },
]
const givenByChip = (v: string) => GIVEN_BY.find((g) => g.value === v)?.chip ?? GIVEN_BY[3].chip
/** a manager giving a task to someone gives it at their own level */
const myLevel = computed<TaskGivenBy | "">(() => {
	const r = session.roles
	return r.md ? "MD" : r.senior_manager ? "Senior Manager" : r.manager ? "Manager" : ""
})

// ------------------------------------------------------------ new task
const sheet = ref(false)
const saving = ref(false)
const form = ref<{ title: string; assigned_to: string; due_date: string; given_by: TaskGivenBy | ""; project: string }>({
	title: "",
	assigned_to: "",
	due_date: "",
	given_by: "",
	project: "",
})
/** "Self" only makes sense for your own task; giving one to someone else starts at your level */
watch(
	() => form.value.assigned_to,
	(to) => {
		if (to && (!form.value.given_by || form.value.given_by === "Self")) form.value.given_by = myLevel.value
	},
)
/** "one": a single task; "many": a pasted list, one task per item */
const mode = ref<"one" | "many">("one")
const modeOptions = [
	{ value: "one" as const, label: "One task" },
	{ value: "many" as const, label: "Many tasks" },
]
const bulkItems = computed(() => (mode.value === "many" ? splitItems(form.value.title) : []))
const canSubmit = computed(
	() =>
		!!form.value.due_date &&
		!!form.value.given_by &&
		(mode.value === "many" ? bulkItems.value.length > 0 && bulkItems.value.length <= MAX_BULK_ITEMS : !!form.value.title.trim()),
)
const people = ref<TaskAssignee[] | null>(null)
const peopleGroups = computed(() => {
	const groups = new Map<string, TaskAssignee[]>()
	for (const p of people.value ?? []) {
		if (!groups.has(p.designation)) groups.set(p.designation, [])
		groups.get(p.designation)!.push(p)
	}
	return [...groups.entries()]
		.sort(([a], [b]) => (a === dept.value ? -1 : b === dept.value ? 1 : !a ? 1 : !b ? -1 : a.localeCompare(b)))
		.map(([designation, members]) => ({ designation, members }))
})
/** ``project``: opened from a project's page, the new task is mapped to it (still changeable) */
async function openSheet(project = "") {
	// on an employee's page the new task is for them
	const to = person.value && person.value !== session.boot?.user ? person.value : ""
	// your own task: you say who it came from; a task you give starts at your level
	form.value = { title: "", assigned_to: to, due_date: "", given_by: to ? myLevel.value : "", project }
	mode.value = "one"
	sheet.value = true
	if (management.value && !people.value) {
		try {
			people.value = (await taskPeople()).filter((p) => p.user !== session.boot?.user)
		} catch {
			people.value = []
		}
	}
}
async function submit() {
	saving.value = true
	try {
		const data = {
			assigned_to: form.value.assigned_to || null,
			due_date: form.value.due_date,
			given_by: form.value.given_by as TaskGivenBy,
			project: form.value.project || null,
		}
		let t: Task
		if (mode.value === "many") {
			const { rows: added } = await addTasks({ ...data, titles: bulkItems.value })
			t = added[0]
			const n = added.length
			toasts.success(t.mine ? `${n} ${n === 1 ? "task" : "tasks"} added` : `${n} ${n === 1 ? "task" : "tasks"} given to ${t.assigned_to.name ?? "them"}`)
		} else {
			t = await addTask({ ...data, title: form.value.title.trim() })
			toasts.success(t.mine ? "Task added" : `Task given to ${t.assigned_to.name ?? "them"}`)
		}
		sheet.value = false
		// stay where the new task shows; otherwise go to the list it landed in
		const visibleHere =
			tab.value === "designations" &&
			dept.value !== null &&
			dept.value === t.designation &&
			(!person.value || person.value === t.assigned_to.user) &&
			(onPeople.value || !showDone.value)
		const target: Tab = t.mine ? "mine" : "given"
		if (visibleHere || (tab.value === target && !showDone.value)) await load()
		else await router.replace({ query: { tab: target } })
	} catch (e) {
		toasts.error("Could not add the task", (e as Error).message)
	} finally {
		saving.value = false
	}
}

// opened from the "+" sheet (/tasks?new=1) or from a notification (/tasks?task=STK-…)
const highlight = ref("")
watch(
	() => route.query.new,
	(v) => {
		if (!v) return
		const project = typeof route.query.project === "string" ? route.query.project : ""
		router.replace({ query: { ...route.query, new: undefined, project: undefined } })
		openSheet(project)
	},
	{ immediate: true },
)
watch(
	() => route.query.task,
	async (v) => {
		if (!v) return
		const name = String(v)
		highlight.value = name
		// a task from a notification is either mine or one I gave
		let target: Tab = "mine"
		try {
			const mine = await listTasks("mine", "active")
			if (!mine.rows.some((r) => r.name === name) && management.value) target = "given"
		} catch {
			/* fall back to My tasks */
		}
		await router.replace({ query: { tab: target } })
		await nextTick()
		window.setTimeout(() => document.getElementById(`task-${name}`)?.scrollIntoView({ block: "center", behavior: "smooth" }), 600)
		window.setTimeout(() => (highlight.value = ""), 4000)
	},
	{ immediate: true },
)
</script>

<template>
	<div class="mx-auto max-w-3xl space-y-4">
		<PullIndicator :distance="ptr.distance.value" :refreshing="ptr.refreshing.value" :threshold="ptr.threshold" />

		<header class="flex items-center justify-between gap-3">
			<div class="min-w-0">
				<h1 class="page-title">Tasks</h1>
				<p class="mt-1 text-[14px] text-ink-500">
					{{ management ? "Who is working on what, designation by designation." : "The work you are doing. Update it as you go." }}
				</p>
			</div>
			<AppButton class="shrink-0" @click="openSheet()"><Plus class="h-4 w-4" /> New task</AppButton>
		</header>

		<SegmentedControl v-if="management" v-model="tabModel" :options="tabs" label="Which tasks" />

		<!-- ============================================================ designation board -->
		<template v-if="onBoard">
			<div v-if="error" class="card">
				<EmptyState :icon="ClipboardList" title="Could not load the tasks" :body="error">
					<AppButton variant="secondary" size="sm" @click="load">Try again</AppButton>
				</EmptyState>
			</div>
			<div v-else-if="!board" class="grid grid-cols-2 gap-3 sm:grid-cols-3">
				<SkeletonBlock v-for="i in 6" :key="i" class="h-32 rounded-2xl" />
			</div>
			<div v-else-if="!board.length" class="card">
				<EmptyState :icon="BadgeCheck" title="No tasks yet" body="Tap “New task” to give the first one." />
			</div>
			<template v-else>
				<p class="px-1 text-[13px] text-ink-500">
					<span class="font-semibold text-ink-800">{{ totalActive }}</span> {{ totalActive === 1 ? "task" : "tasks" }} to do across
					{{ board.length }} {{ board.length === 1 ? "designation" : "designations" }}. Tap a designation to see them.
				</p>
				<div class="grid grid-cols-2 gap-3 sm:grid-cols-3">
					<button
						v-for="d in board"
						:key="d.designation"
						type="button"
						class="card group flex flex-col p-4 text-left transition hover:-translate-y-0.5 hover:border-brand-300 hover:shadow-md active:scale-[.98]"
						:aria-label="`${deptLabel(d.designation)}: ${d.employees} employees, ${d.active} tasks to do`"
						@click="openDesignation(d)"
					>
						<span class="flex items-start justify-between gap-2">
							<span class="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-brand-50 text-brand-600">
								<BadgeCheck class="h-5 w-5" aria-hidden="true" />
							</span>
							<span
								v-if="d.overdue"
								class="rounded-full bg-red-50 px-2 py-0.5 text-[11px] font-semibold text-red-700 ring-1 ring-inset ring-red-200"
								>{{ d.overdue }} overdue</span
							>
						</span>
						<span class="mt-3 flex items-end gap-1.5">
							<span class="text-3xl font-bold tabular-nums leading-none" :class="d.active ? 'text-ink-900' : 'text-ink-300'">{{ d.active }}</span>
							<span class="pb-0.5 text-[12px] text-ink-500">{{ d.active === 1 ? "task" : "tasks" }}</span>
							<ArrowRight class="mb-0.5 ml-auto h-4 w-4 text-ink-300 transition group-hover:translate-x-0.5 group-hover:text-brand-600" aria-hidden="true" />
						</span>
						<span class="mt-1.5 line-clamp-2 text-[13px] font-semibold leading-snug text-ink-800">{{ deptLabel(d.designation) }}</span>
						<span v-if="d.designation" class="mt-1 inline-flex items-center gap-1 text-[12px] text-ink-600">
							<Users class="h-3.5 w-3.5 text-ink-400" aria-hidden="true" />{{ d.employees }} {{ d.employees === 1 ? "employee" : "employees" }}
						</span>
						<span class="mt-2 flex flex-wrap gap-x-2.5 gap-y-0.5 text-[11px] text-ink-500">
							<span class="inline-flex items-center gap-1"><i class="h-1.5 w-1.5 rounded-full bg-amber-500" />{{ d.pending }} pending</span>
							<span class="inline-flex items-center gap-1"><i class="h-1.5 w-1.5 rounded-full bg-sky-500" />{{ d.in_progress }} working</span>
							<span v-if="d.awaiting" class="inline-flex items-center gap-1"><i class="h-1.5 w-1.5 rounded-full bg-violet-500" />{{ d.awaiting }} to close</span>
							<span class="inline-flex items-center gap-1"><i class="h-1.5 w-1.5 rounded-full bg-emerald-500" />{{ d.completed }} done</span>
						</span>
					</button>
				</div>
			</template>
		</template>

		<!-- ============================================================ a designation's people -->
		<template v-else-if="onPeople">
			<button
				type="button"
				class="-ml-1 flex items-center gap-1 rounded-lg px-1 py-1 text-left text-[15px] font-semibold text-ink-900 hover:text-brand-700"
				@click="goBack"
			>
				<ChevronLeft class="h-5 w-5 shrink-0 text-ink-400" aria-hidden="true" />
				<span class="sr-only">Back to designations:</span>
				{{ deptLabel(dept ?? "") }}
			</button>

			<div v-if="error" class="card">
				<EmptyState :icon="Users" title="Could not load the people" :body="error">
					<AppButton variant="secondary" size="sm" @click="load">Try again</AppButton>
				</EmptyState>
			</div>
			<div v-else-if="!members" class="space-y-2.5">
				<SkeletonBlock v-for="i in 5" :key="i" class="h-20 rounded-2xl" />
			</div>
			<div v-else-if="!members.length" class="card">
				<EmptyState :icon="Users" title="Nobody here yet" body="No employees with a login have this designation." />
			</div>
			<template v-else>
				<p class="px-1 text-[13px] text-ink-500">
					<span class="font-semibold text-ink-800">{{ employeeCount }}</span> {{ employeeCount === 1 ? "employee" : "employees" }}<template
						v-if="members.length > employeeCount"
						> (+{{ members.length - employeeCount }} with tasks here)</template
					> ·
					<span class="font-semibold text-ink-800">{{ deptTotals.active }}</span> pending ·
					<span class="font-semibold text-ink-800">{{ deptTotals.today }}</span> due today. Tap a person to see their tasks.
				</p>
				<ul class="grid gap-3 sm:grid-cols-2">
					<li v-for="m in members" :key="m.user" class="card relative">
						<button
							type="button"
							class="group flex w-full gap-3.5 rounded-2xl p-3 text-left transition hover:bg-ink-50/60 active:scale-[.99]"
							:aria-label="`${m.name || m.user}: ${m.active} pending, ${m.today_total} due today`"
							@click="openPerson(m)"
						>
							<PersonPhoto :name="m.name" :photo="m.photo" class="h-28 w-28" />
							<span class="flex min-w-0 flex-1 flex-col">
								<span class="pr-10">
									<span class="block text-[15px] font-semibold leading-snug text-ink-900">{{ m.name || m.user }}</span>
									<span v-if="m.department" class="block truncate text-[12px] text-ink-500">{{ m.department }}</span>
								</span>
								<span v-if="m.overdue || m.in_progress || m.awaiting" class="mt-1 flex flex-wrap gap-1.5 text-[11px]">
									<span
										v-if="m.overdue"
										class="inline-flex items-center gap-0.5 rounded-full bg-red-50 px-1.5 py-0.5 font-semibold text-red-700 ring-1 ring-inset ring-red-200"
										><AlertTriangle class="h-3 w-3" aria-hidden="true" />{{ m.overdue }} overdue</span
									>
									<span v-if="m.in_progress" class="py-0.5 text-ink-500">{{ m.in_progress }} being worked on</span>
									<span v-if="m.awaiting" class="py-0.5 text-violet-700">{{ m.awaiting }} done, waiting to close</span>
								</span>
								<span class="mt-auto flex gap-2 pt-2 text-center">
									<span class="flex-1 rounded-xl px-1.5 py-1.5" :class="m.active ? 'bg-amber-50 text-amber-800' : 'bg-ink-50 text-ink-400'">
										<span class="block text-xl font-bold tabular-nums leading-none">{{ m.active }}</span>
										<span class="mt-1 block text-[10px] font-medium uppercase tracking-wide">Pending</span>
									</span>
									<span class="flex-1 rounded-xl px-1.5 py-1.5" :class="m.today_total ? 'bg-sky-50 text-sky-800' : 'bg-ink-50 text-ink-400'">
										<span class="block text-xl font-bold tabular-nums leading-none">{{ m.today_total }}</span>
										<span class="mt-1 block text-[10px] font-medium uppercase tracking-wide">
											{{ m.today_total && m.today_done ? `Today · ${m.today_done} done` : "Today" }}
										</span>
									</span>
								</span>
							</span>
						</button>
						<a
							v-if="m.phone"
							:href="`tel:${m.phone}`"
							:title="`Call ${m.name ?? ''} · ${m.phone}`"
							:aria-label="`Call ${m.name ?? ''}`"
							class="absolute right-3 top-3 flex h-9 w-9 items-center justify-center rounded-full bg-emerald-50 text-emerald-700 ring-1 ring-inset ring-emerald-200 transition hover:bg-emerald-100 active:scale-90"
						>
							<Phone class="h-4 w-4" />
						</a>
					</li>
				</ul>
			</template>
		</template>

		<!-- ============================================================ task lists -->
		<template v-else>
			<button
				v-if="dept !== null"
				type="button"
				class="-ml-1 flex items-center gap-1 rounded-lg px-1 py-1 text-left text-[15px] font-semibold text-ink-900 hover:text-brand-700"
				@click="goBack"
			>
				<ChevronLeft class="h-5 w-5 shrink-0 text-ink-400" aria-hidden="true" />
				<span class="sr-only">Back to</span>
				{{ deptLabel(dept) }}
			</button>

			<!-- the employee: a big photo so they are easy to recognise -->
			<div v-if="personInfo" class="card relative flex items-center gap-4 p-3 sm:p-4">
				<PersonPhoto :name="personInfo.name" :photo="personInfo.photo" class="h-36 w-36 text-4xl sm:h-44 sm:w-44" />
				<div class="min-w-0 flex-1 pr-10">
					<h2 class="text-lg font-bold leading-snug text-ink-900">{{ personInfo.name || personInfo.user }}</h2>
					<p class="mt-0.5 text-[13px] text-ink-600">{{ deptLabel(dept ?? "") }}</p>
					<p v-if="personMeta?.department" class="mt-0.5 text-[12px] text-ink-500">{{ personMeta.department }}</p>
				</div>
				<a
					v-if="personInfo.phone"
					:href="`tel:${personInfo.phone}`"
					:title="`Call ${personInfo.name ?? ''} · ${personInfo.phone}`"
					:aria-label="`Call ${personInfo.name ?? ''}`"
					class="absolute right-3 top-3 flex h-10 w-10 items-center justify-center rounded-full bg-emerald-50 text-emerald-700 ring-1 ring-inset ring-emerald-200 transition hover:bg-emerald-100 active:scale-90"
				>
					<Phone class="h-4 w-4" />
				</a>
			</div>

			<div v-if="personMeta" class="grid grid-cols-3 gap-2 text-center">
				<div class="card px-2 py-2.5">
					<p class="text-xl font-bold tabular-nums text-amber-700">{{ personMeta.active }}</p>
					<p class="text-[11px] text-ink-500">Pending</p>
				</div>
				<div class="card px-2 py-2.5">
					<p class="text-xl font-bold tabular-nums text-sky-700">
						{{ personMeta.today_total }}
					</p>
					<p class="text-[11px] text-ink-500">Due today<template v-if="personMeta.today_total"> · {{ personMeta.today_done }} done</template></p>
				</div>
				<div class="card px-2 py-2.5">
					<p class="text-xl font-bold tabular-nums" :class="personMeta.overdue ? 'text-red-600' : 'text-ink-300'">{{ personMeta.overdue }}</p>
					<p class="text-[11px] text-ink-500">Overdue</p>
				</div>
			</div>

			<SegmentedControl v-model="doneModel" :options="doneOptions" label="Show" />

			<p
				v-if="tab === 'given' && !showDone && counts.to_close"
				class="rounded-xl bg-violet-50 px-3 py-2 text-[13px] text-violet-800 ring-1 ring-inset ring-violet-200"
			>
				<span class="font-semibold">{{ counts.to_close }}</span> {{ counts.to_close === 1 ? "task is" : "tasks are" }} done and waiting for you to check and close.
			</p>

			<div v-if="error" class="card">
				<EmptyState :icon="ClipboardList" title="Could not load the tasks" :body="error">
					<AppButton variant="secondary" size="sm" @click="load">Try again</AppButton>
				</EmptyState>
			</div>
			<div v-else-if="!rows" class="space-y-2.5">
				<SkeletonBlock v-for="i in 4" :key="i" class="h-24 rounded-2xl" />
			</div>
			<div v-else-if="!rows.length" class="card">
				<EmptyState
					:icon="ClipboardList"
					:title="showDone ? 'Nothing completed yet' : tab === 'mine' ? 'No tasks for you right now' : tab === 'given' ? 'You haven\'t given any tasks' : 'Nothing to do here'"
					:body="showDone ? 'Completed tasks show here.' : tab === 'mine' ? 'Add what you are working on with “New task”.' : 'Tap “New task” to give one.'"
				/>
			</div>

			<TransitionGroup v-else tag="ul" name="task" class="space-y-2.5">
				<li
					v-for="t in rows"
					:id="`task-${t.name}`"
					:key="t.name"
					class="card p-3.5 transition sm:p-4"
					:class="highlight === t.name && '!border-brand-500 ring-2 ring-brand-500/30'"
				>
					<div class="flex items-start gap-2">
						<p class="min-w-0 flex-1 whitespace-pre-wrap break-words text-[15px] font-medium leading-snug text-ink-900" :class="t.status === 'Completed' && 'text-ink-500 line-through'">
							{{ t.title }}
						</p>
						<span
							v-if="!t.can_update"
							class="shrink-0 whitespace-nowrap rounded-full px-2 py-0.5 text-xs font-medium ring-1 ring-inset"
							:class="statusMeta(t.status).badge"
							>{{ statusMeta(t.status).label }}</span
						>
						<button
							v-if="t.can_remove"
							type="button"
							class="-mr-1.5 -mt-1.5 flex h-9 w-9 shrink-0 items-center justify-center rounded-lg text-ink-300 hover:bg-red-50 hover:text-red-600"
							aria-label="Remove task"
							@click="remove(t)"
						>
							<Trash2 class="h-4 w-4" />
						</button>
					</div>

					<!-- who gave it, who is working on it, and a call button -->
					<div class="mt-2.5 flex flex-wrap items-center gap-x-4 gap-y-2">
						<div v-for="p in peopleOf(t)" :key="p.label" class="flex min-w-0 items-center gap-2">
							<UserAvatar :name="p.person.name" :photo="p.person.photo" size="sm" />
							<span class="min-w-0">
								<span class="block text-[11px] leading-tight text-ink-500">{{ p.label }}</span>
								<span class="block truncate text-[13px] font-medium leading-tight text-ink-800">{{ p.person.name || p.person.user }}</span>
							</span>
							<a
								v-if="p.person.phone"
								:href="`tel:${p.person.phone}`"
								:title="`Call ${p.person.name ?? ''} · ${p.person.phone}`"
								:aria-label="`Call ${p.person.name ?? ''}`"
								class="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-emerald-50 text-emerald-700 ring-1 ring-inset ring-emerald-200 transition hover:bg-emerald-100 active:scale-90"
							>
								<Phone class="h-4 w-4" />
							</a>
						</div>
						<span
							v-if="t.given_by"
							class="rounded-full px-2 py-0.5 text-[11px] font-medium ring-1 ring-inset"
							:class="givenByChip(t.given_by)"
							>Given by: {{ t.given_by }}</span
						>
						<span v-else-if="t.own && tab === 'mine'" class="text-[12px] text-ink-500">My own task</span>
						<span v-else-if="t.own" class="rounded-full bg-ink-100 px-2 py-0.5 text-[11px] font-medium text-ink-600">Own task</span>
						<ProjectChip v-if="t.project" :name="t.project" :label="t.project_name" link />
					</div>

					<!-- a manager's task the worker has finished: the manager checks it and closes it (or sends it back) -->
					<div
						v-if="t.status === 'Awaiting Closure'"
						class="mt-3 rounded-xl bg-violet-50 px-3 py-2.5 text-[13px] text-violet-900 ring-1 ring-inset ring-violet-200"
					>
						<p v-if="t.can_close">
							<span class="font-semibold">{{ t.mine ? "Marked done" : `${t.assigned_to.name || t.assigned_to.user} marked this done` }}</span
							><template v-if="t.submitted_at"> on {{ formatDate(t.submitted_at) }}</template>. Check the work, then close it.
						</p>
						<p v-else>
							<span class="font-semibold">Done.</span> Still open until {{ giverName(t) }} checks and closes it.
						</p>
						<div v-if="t.can_close" class="mt-2 flex flex-wrap gap-2">
							<button
								type="button"
								class="h-9 rounded-lg bg-emerald-600 px-3.5 text-[13px] font-semibold text-white shadow-sm transition hover:bg-emerald-700 active:scale-95 disabled:opacity-50"
								:disabled="busy.has(t.name)"
								@click="setStatus(t, 'Completed')"
							>
								Close task
							</button>
							<button
								type="button"
								class="h-9 rounded-lg bg-white px-3.5 text-[13px] font-medium text-ink-700 ring-1 ring-inset ring-ink-200 transition hover:ring-ink-300 active:scale-95 disabled:opacity-50"
								:disabled="busy.has(t.name)"
								@click="setStatus(t, 'In Progress')"
							>
								Send back
							</button>
						</div>
					</div>

					<div class="mt-3 flex flex-wrap items-center justify-between gap-2">
						<!-- status: one tap -->
						<div v-if="t.can_update && !(t.status === 'Awaiting Closure' && t.can_close)" class="inline-flex rounded-xl bg-ink-100 p-1" role="group" aria-label="Status">
							<button
								v-for="s in STATUS"
								:key="s.value"
								type="button"
								class="h-8 rounded-lg px-3 text-[13px] font-medium transition active:scale-95"
								:class="buttonOn(t, s.value) ? [buttonOn(t, s.value), 'shadow-sm'] : 'text-ink-600 hover:text-ink-900'"
								:aria-pressed="!!buttonOn(t, s.value)"
								:disabled="busy.has(t.name)"
								@click="setStatus(t, s.value)"
							>
								{{ s.label }}
							</button>
						</div>
						<span v-else />
						<span
							v-if="t.due_date && (t.status === 'Pending' || t.status === 'In Progress')"
							class="inline-flex items-center gap-1 text-xs"
							:class="t.overdue ? 'font-medium text-red-600' : 'text-ink-500'"
						>
							<CalendarDays class="h-3.5 w-3.5" aria-hidden="true" /> {{ dueLabel(t) }}
						</span>
						<span v-else-if="t.completed_at" class="text-xs text-ink-500">{{ t.needs_closure ? "Closed" : "Done" }} {{ formatDate(t.completed_at) }}</span>
					</div>
				</li>
			</TransitionGroup>
		</template>

		<!-- ============================================================ new task -->
		<BottomSheet :open="sheet" title="New task" @close="sheet = false">
			<form class="space-y-3" @submit.prevent="submit">
				<SegmentedControl v-model="mode" :options="modeOptions" label="How many tasks" />
				<textarea
					v-if="mode === 'one'"
					v-model="form.title"
					rows="3"
					maxlength="500"
					class="input"
					placeholder="What needs to be done?"
					aria-label="Task"
				/>
				<template v-else>
					<textarea
						v-model="form.title"
						rows="6"
						maxlength="20000"
						class="input"
						placeholder="1. Clean the lab, 2. Order chalk, 3. Fix the fan"
						aria-label="Tasks, numbered or one per line"
					/>
					<BulkPreview :items="bulkItems" noun="task" noun-plural="tasks" />
				</template>
				<div v-if="management">
					<label for="task-person" class="label">Who will do it?</label>
					<select id="task-person" v-model="form.assigned_to" class="input">
						<option value="">Me</option>
						<optgroup v-for="g in peopleGroups" :key="g.designation" :label="deptLabel(g.designation)">
							<option v-for="p in g.members" :key="p.user" :value="p.user">{{ p.name || p.user }}</option>
						</optgroup>
					</select>
				</div>
				<fieldset>
					<legend class="label">Who gave this task?</legend>
					<div class="grid grid-cols-2 gap-2 sm:grid-cols-4" role="radiogroup" aria-label="Who gave this task?">
						<button
							v-for="g in GIVEN_BY"
							:key="g.value"
							type="button"
							role="radio"
							:aria-checked="form.given_by === g.value"
							:disabled="g.value === 'Self' && !!form.assigned_to"
							:title="g.value === 'Self' && form.assigned_to ? 'Self is only for your own task' : undefined"
							class="h-11 rounded-xl px-2 text-[14px] font-medium ring-1 ring-inset transition active:scale-95 disabled:cursor-not-allowed disabled:opacity-40"
							:class="form.given_by === g.value ? 'bg-brand-600 text-white ring-brand-600 shadow-sm' : 'bg-white text-ink-700 ring-ink-200 hover:ring-brand-300'"
							@click="form.given_by = g.value"
						>
							{{ g.label }}
						</button>
					</div>
				</fieldset>
				<div>
					<label for="task-date" class="label">Deadline</label>
					<input id="task-date" v-model="form.due_date" type="date" class="input" required />
				</div>
				<ProjectSelect id="task-project" v-model="form.project" />
				<AppButton type="submit" block size="lg" :loading="saving" :disabled="!canSubmit">
					<template v-if="mode === 'many' && bulkItems.length">
						{{ form.assigned_to ? "Give" : "Add" }} {{ bulkItems.length }} {{ bulkItems.length === 1 ? "task" : "tasks" }}
					</template>
					<template v-else>{{ form.assigned_to ? "Give task" : "Add task" }}</template>
					<ChevronRight class="h-4 w-4" />
				</AppButton>
			</form>
		</BottomSheet>
	</div>
</template>

<style scoped>
.task-leave-active {
	transition: all 0.25s ease;
}
.task-leave-to {
	opacity: 0;
	transform: translateX(12px);
}
</style>
