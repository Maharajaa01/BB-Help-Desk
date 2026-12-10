<script setup lang="ts">
import { CalendarDays, Check, ListTodo, Plus, Send, Trash2, UserRound } from "lucide-vue-next"
import { computed, onMounted, ref, watch } from "vue"
import { useRoute, useRouter } from "vue-router"

import { addTodo, addTodos, listTodos, removeTodo, setTodoDone, todoPeople } from "@/api/helpdesk"
import type { Person, Todo, TodoPriority } from "@/api/types"
import BulkPreview from "@/components/BulkPreview.vue"
import PullIndicator from "@/components/PullIndicator.vue"
import AppButton from "@/components/ui/AppButton.vue"
import BottomSheet from "@/components/ui/BottomSheet.vue"
import EmptyState from "@/components/ui/EmptyState.vue"
import SegmentedControl from "@/components/ui/SegmentedControl.vue"
import SkeletonBlock from "@/components/ui/SkeletonBlock.vue"
import { usePullToRefresh } from "@/composables/usePullToRefresh"
import { MAX_BULK_ITEMS, splitItems } from "@/lib/bulk"
import { formatDate, parseDate } from "@/lib/format"
import { useConfirm } from "@/stores/confirm"
import { useSession } from "@/stores/session"
import { useToasts } from "@/stores/toast"

type Scope = "mine" | "given"
const session = useSession()
const route = useRoute()
const router = useRouter()
const toasts = useToasts()
const confirm = useConfirm()

const scope = ref<Scope>("mine")
const showDone = ref(false)
const rows = ref<Todo[] | null>(null)
const counts = ref({ mine: 0, given: 0 })
const error = ref("")
const pending = ref(new Set<string>())

const management = computed(() => session.roles.management)
const scopes = computed(() => [
	{ value: "mine" as Scope, label: "My to-dos", count: counts.value.mine },
	{ value: "given" as Scope, label: "Given by me", count: counts.value.given },
])

async function load() {
	error.value = ""
	try {
		const res = await listTodos(scope.value, showDone.value ? "Closed" : "Open")
		rows.value = res.rows
		counts.value = res.counts
	} catch (e) {
		error.value = (e as Error).message
	}
}
watch([scope, showDone], () => {
	rows.value = null
	load()
})
onMounted(load)
const ptr = usePullToRefresh(load)

// ------------------------------------------------------------ quick add
const quick = ref("")
const adding = ref(false)
async function quickAdd() {
	const text = quick.value.trim()
	if (!text) return
	if (splitItems(text).length > 1 && /^\(?\d{1,3}\s*[.)]/.test(text)) {
		openSheet(true)
		return
	}
	adding.value = true
	try {
		await addTodo({ text, priority: "Medium" })
		quick.value = ""
		if (scope.value !== "mine" || showDone.value) {
			scope.value = "mine"
			showDone.value = false
		} else await load()
	} catch (e) {
		toasts.error("Could not add the to-do", (e as Error).message)
	} finally {
		adding.value = false
	}
}

// ------------------------------------------------------------ full add sheet
const sheet = ref(false)
const form = ref({ text: "", date: "", priority: "Medium" as TodoPriority, allocated_to: "" })
const people = ref<Person[] | null>(null)
/** "one": a single to-do; "many": a pasted list, one to-do per item */
const mode = ref<"one" | "many">("one")
const modeOptions = [
	{ value: "one" as const, label: "One to-do" },
	{ value: "many" as const, label: "Many to-dos" },
]
const bulkItems = computed(() => (mode.value === "many" ? splitItems(form.value.text) : []))
const canSubmit = computed(() =>
	mode.value === "many" ? bulkItems.value.length > 0 && bulkItems.value.length <= MAX_BULK_ITEMS : !!form.value.text.trim(),
)
async function openSheet(many = false) {
	form.value = { text: quick.value.trim(), date: "", priority: "Medium", allocated_to: "" }
	mode.value = many || splitItems(form.value.text).length > 1 ? "many" : "one"
	sheet.value = true
	if (management.value && !people.value) {
		try {
			people.value = (await todoPeople()).filter((p) => p.user !== session.boot?.user)
		} catch {
			people.value = []
		}
	}
}
async function submitSheet() {
	adding.value = true
	try {
		const data = { date: form.value.date || null, priority: form.value.priority, allocated_to: form.value.allocated_to || null }
		if (mode.value === "many") {
			const n = (await addTodos({ ...data, texts: bulkItems.value })).rows.length
			toasts.success(`${n} ${n === 1 ? "to-do" : "to-dos"} ${form.value.allocated_to ? "sent" : "added"}`)
		} else {
			await addTodo({ ...data, text: form.value.text.trim() })
			toasts.success(form.value.allocated_to ? "To-do sent" : "To-do added")
		}
		sheet.value = false
		quick.value = ""
		const target: Scope = form.value.allocated_to ? "given" : "mine"
		if (scope.value !== target || showDone.value) {
			scope.value = target
			showDone.value = false
		} else await load()
	} catch (e) {
		toasts.error("Could not add the to-do", (e as Error).message)
	} finally {
		adding.value = false
	}
}

// opened from the "+" sheet (/todos?new=1): show the form, then drop the flag so
// back/refresh doesn't reopen it
watch(
	() => route.query.new,
	(v) => {
		if (!v) return
		router.replace({ query: { ...route.query, new: undefined } })
		openSheet()
	},
	{ immediate: true },
)

// ------------------------------------------------------------ row actions
async function toggle(t: Todo) {
	if (pending.value.has(t.name)) return
	pending.value.add(t.name)
	const done = t.status !== "Closed"
	try {
		await setTodoDone(t.name, done)
		t.status = done ? "Closed" : "Open"
		// let the tick animation play before the row leaves the list
		window.setTimeout(() => {
			rows.value = rows.value?.filter((r) => r.name !== t.name) ?? null
			const key = scope.value
			counts.value[key] = Math.max(0, counts.value[key] + (done ? -1 : 1))
		}, 450)
		if (done) toasts.success("Done!", t.text.length > 60 ? t.text.slice(0, 60) + "…" : t.text)
	} catch (e) {
		toasts.error("Could not update", (e as Error).message)
	} finally {
		pending.value.delete(t.name)
	}
}

async function remove(t: Todo) {
	const ok = await confirm.ask({ title: "Remove this to-do?", body: t.text, confirmLabel: "Remove", tone: "danger" })
	if (!ok) return
	try {
		await removeTodo(t.name)
		rows.value = rows.value?.filter((r) => r.name !== t.name) ?? null
		if (t.status === "Open") counts.value[scope.value] = Math.max(0, counts.value[scope.value] - 1)
	} catch (e) {
		toasts.error("Could not remove", (e as Error).message)
	}
}

const today = new Date(new Date().toDateString()).getTime()
function dueTone(t: Todo) {
	const d = parseDate(t.date)?.getTime()
	if (!d || t.status === "Closed") return "text-ink-500"
	if (d < today) return "text-red-600 font-medium"
	if (d === today) return "text-amber-700 font-medium"
	return "text-ink-500"
}
function dueLabel(t: Todo) {
	const d = parseDate(t.date)?.getTime()
	if (!d) return ""
	if (d === today) return "Today"
	if (d === today + 86_400_000) return "Tomorrow"
	return (d < today && t.status !== "Closed" ? "Overdue · " : "") + formatDate(t.date)
}
</script>

<template>
	<div class="mx-auto max-w-2xl space-y-4">
		<PullIndicator :distance="ptr.distance.value" :refreshing="ptr.refreshing.value" :threshold="ptr.threshold" />

		<header class="flex items-end justify-between gap-3">
			<div>
				<h1 class="page-title">To-do</h1>
				<p class="mt-1 text-[14px] text-ink-500">Your own list. Tick things off as you go.</p>
			</div>
			<AppButton class="hidden sm:inline-flex" @click="openSheet()"><Plus class="h-4 w-4" /> New to-do</AppButton>
		</header>

		<!-- quick add -->
		<form class="flex items-center gap-2 rounded-2xl border border-ink-200 bg-white p-1.5 pl-4 shadow-card focus-within:border-brand-400" @submit.prevent="quickAdd">
			<Plus class="h-5 w-5 shrink-0 text-ink-400" aria-hidden="true" />
			<input
				v-model="quick"
				maxlength="20000"
				class="h-10 min-w-0 flex-1 border-0 bg-transparent p-0 text-[16px] text-ink-900 placeholder:text-ink-400 focus:outline-none focus:ring-0 sm:text-[15px]"
				placeholder="Add a to-do…"
				aria-label="Add a to-do"
				enterkeyhint="done"
			/>
			<button
				type="button"
				class="flex h-10 w-10 items-center justify-center rounded-xl text-ink-500 hover:bg-ink-100"
				aria-label="More options"
				@click="openSheet()"
			>
				<CalendarDays class="h-5 w-5" />
			</button>
			<AppButton type="submit" :loading="adding && !sheet" :disabled="!quick.trim()" class="!h-10 !w-10 !p-0" aria-label="Add">
				<Send class="h-4 w-4" />
			</AppButton>
		</form>

		<div class="flex flex-wrap items-center justify-between gap-2">
			<SegmentedControl v-if="management" v-model="scope" :options="scopes" label="Which to-dos" />
			<span v-else />
			<label class="inline-flex items-center gap-2 text-[13px] text-ink-600">
				<input v-model="showDone" type="checkbox" class="h-4 w-4 rounded border-ink-300 text-brand-600" /> Show done
			</label>
		</div>

		<div v-if="error" class="card">
			<EmptyState :icon="ListTodo" title="Could not load your to-dos" :body="error">
				<AppButton variant="secondary" size="sm" @click="load">Try again</AppButton>
			</EmptyState>
		</div>
		<div v-else-if="!rows" class="space-y-2">
			<SkeletonBlock v-for="i in 4" :key="i" class="h-16 rounded-2xl" />
		</div>
		<div v-else-if="!rows.length" class="card">
			<EmptyState
				:icon="ListTodo"
				:title="showDone ? 'Nothing done yet' : scope === 'given' ? 'You haven\'t given any to-dos' : 'All clear!'"
				:body="showDone ? 'Finished to-dos will show here.' : scope === 'given' ? 'To-dos you give to your team show here until they are done.' : 'Add something above to keep track of it.'"
			/>
		</div>

		<TransitionGroup v-else tag="ul" name="todo" class="space-y-2">
			<li
				v-for="t in rows"
				:key="t.name"
				class="card flex items-start gap-3 p-3.5 transition"
				:class="t.status === 'Closed' && !showDone ? 'opacity-60' : ''"
			>
				<button
					type="button"
					class="mt-0.5 flex h-7 w-7 shrink-0 items-center justify-center rounded-full border-2 transition active:scale-90"
					:class="t.status === 'Closed' ? 'border-emerald-500 bg-emerald-500 text-white' : 'border-ink-300 text-transparent hover:border-emerald-400'"
					:aria-label="t.status === 'Closed' ? 'Mark as not done' : 'Mark as done'"
					:aria-pressed="t.status === 'Closed'"
					@click="toggle(t)"
				>
					<Check class="h-4 w-4" stroke-width="3" />
				</button>
				<div class="min-w-0 flex-1">
					<p class="whitespace-pre-wrap break-words text-[15px] leading-snug text-ink-900" :class="t.status === 'Closed' && 'text-ink-500 line-through'">
						{{ t.text }}
					</p>
					<div class="mt-1.5 flex flex-wrap items-center gap-x-3 gap-y-1 text-xs">
						<span v-if="t.date" class="inline-flex items-center gap-1" :class="dueTone(t)">
							<CalendarDays class="h-3.5 w-3.5" /> {{ dueLabel(t) }}
						</span>
						<span v-if="t.priority === 'High'" class="rounded-full bg-red-50 px-2 py-0.5 font-medium text-red-700">High</span>
						<span v-if="scope === 'given'" class="inline-flex items-center gap-1 text-ink-500">
							<UserRound class="h-3.5 w-3.5" /> For {{ t.allocated_to.name }}
						</span>
						<span v-else-if="t.assigned_by && t.assigned_by.user !== t.allocated_to.user" class="inline-flex items-center gap-1 text-ink-500">
							<UserRound class="h-3.5 w-3.5" /> From {{ t.assigned_by.name }}
						</span>
						<RouterLink
							v-if="t.issue"
							:to="{ name: 'issue', params: { name: t.issue } }"
							class="font-mono font-medium text-brand-700 hover:underline"
							>{{ t.issue }}</RouterLink
						>
						<span v-else-if="t.reference_type" class="text-ink-400">{{ t.reference_type }}</span>
					</div>
				</div>
				<button
					v-if="t.can_remove"
					type="button"
					class="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg text-ink-300 hover:bg-red-50 hover:text-red-600"
					aria-label="Remove"
					@click="remove(t)"
				>
					<Trash2 class="h-4 w-4" />
				</button>
			</li>
		</TransitionGroup>

		<BottomSheet :open="sheet" title="New to-do" @close="sheet = false">
			<form class="space-y-3" @submit.prevent="submitSheet">
				<SegmentedControl v-model="mode" :options="modeOptions" label="How many to-dos" />
				<textarea
					v-if="mode === 'one'"
					v-model="form.text"
					rows="3"
					maxlength="1000"
					class="input"
					placeholder="What needs to be done?"
					aria-label="To-do"
				/>
				<template v-else>
					<textarea
						v-model="form.text"
						rows="6"
						maxlength="20000"
						class="input"
						placeholder="1. Call parents, 2. Update register, 3. Submit report"
						aria-label="To-dos, numbered or one per line"
					/>
					<BulkPreview :items="bulkItems" noun="to-do" noun-plural="to-dos" />
				</template>
				<div class="grid grid-cols-2 gap-3">
					<div>
						<label for="todo-date" class="label">Due date</label>
						<input id="todo-date" v-model="form.date" type="date" class="input" />
					</div>
					<div>
						<label for="todo-priority" class="label">Priority</label>
						<select id="todo-priority" v-model="form.priority" class="input">
							<option value="High">High</option>
							<option value="Medium">Normal</option>
							<option value="Low">Low</option>
						</select>
					</div>
				</div>
				<div v-if="management">
					<label for="todo-person" class="label">For</label>
					<select id="todo-person" v-model="form.allocated_to" class="input">
						<option value="">Me</option>
						<option v-for="p in people ?? []" :key="p.user" :value="p.user">{{ p.name || p.user }}</option>
					</select>
				</div>
				<AppButton type="submit" block size="lg" :loading="adding" :disabled="!canSubmit">
					<template v-if="mode === 'many' && bulkItems.length">
						{{ form.allocated_to ? "Send" : "Add" }} {{ bulkItems.length }} {{ bulkItems.length === 1 ? "to-do" : "to-dos" }}
					</template>
					<template v-else>{{ form.allocated_to ? "Send to-do" : "Add to-do" }}</template>
				</AppButton>
			</form>
		</BottomSheet>
	</div>
</template>

<style scoped>
.todo-leave-active {
	transition: all 0.25s ease;
}
.todo-leave-to {
	opacity: 0;
	transform: translateX(24px);
}
.todo-enter-from {
	opacity: 0;
	transform: translateY(-6px);
}
.todo-enter-active {
	transition: all 0.2s ease;
}
</style>
