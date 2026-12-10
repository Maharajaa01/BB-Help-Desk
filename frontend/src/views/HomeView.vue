<script setup lang="ts">
import {
	AlertTriangle,
	ArrowRight,
	Bug,
	ChevronRight,
	CheckCircle2,
	ClipboardList,
	Clock3,
	Hand,
	Inbox,
	Lightbulb,
	MapPinned,
	Megaphone,
	MessageSquareReply,
	RotateCcw,
	Smartphone,
	Sparkles,
	ThumbsUp,
	Users,
	XCircle,
} from "lucide-vue-next"
import { computed, onMounted, ref } from "vue"

import type { DutySlot, MyDuty } from "@/api/duty"
import { dutyView, myDuties, timeOf } from "@/api/duty"
import { announcementFeed, listSuggestions } from "@/api/engagement"
import type { AnnouncementCard, SuggestionCard } from "@/api/engagement"
import { mySummary, taskBoard } from "@/api/helpdesk"
import AnnouncementCardItem from "@/components/AnnouncementCard.vue"
import MyDutyCard from "@/components/duty/MyDutyCard.vue"
import type { Summary } from "@/api/types"
import InstallCard from "@/components/InstallCard.vue"
import PushCard from "@/components/PushCard.vue"
import IssueListItem from "@/components/IssueListItem.vue"
import SuggestionStatus from "@/components/SuggestionStatus.vue"
import PullIndicator from "@/components/PullIndicator.vue"
import AppButton from "@/components/ui/AppButton.vue"
import EmptyState from "@/components/ui/EmptyState.vue"
import SkeletonBlock from "@/components/ui/SkeletonBlock.vue"
import { usePullToRefresh } from "@/composables/usePullToRefresh"
import { LOCALE, timeAgo } from "@/lib/format"
import { useSession } from "@/stores/session"

const session = useSession()
const summary = ref<Summary | null>(null)
const error = ref("")

const hour = new Date().getHours()
const greeting = hour < 12 ? "Good morning" : hour < 17 ? "Good afternoon" : "Good evening"
const greetingEmoji = hour < 12 ? "☀️" : hour < 17 ? "🌤️" : "🌙"
const today = new Date().toLocaleDateString(LOCALE, { weekday: "long", day: "numeric", month: "long" })

/** a different friendly line each day */
const NUDGES = [
	"Every small fix makes the whole team stronger.",
	"Your voice shapes how we work. Keep it coming!",
	"Spotted something odd? Let us know, we're listening.",
	"Great ideas start small. Share yours today.",
	"Together we make Black Building Academy better.",
	"A problem shared is a problem half solved.",
	"Thanks for helping us improve, one step at a time.",
]
const nudge = NUDGES[Math.floor(Date.now() / 86_400_000) % NUDGES.length]

const stats = computed(() => [
	{ key: "open", label: "Open", value: summary.value?.counts.open ?? 0, icon: Clock3, dot: "bg-sky-300" },
	{ key: "awaiting", label: "To review", value: summary.value?.counts.awaiting ?? 0, icon: MessageSquareReply, dot: "bg-fuchsia-300" },
	{ key: "resolved", label: "Resolved", value: summary.value?.counts.resolved ?? 0, icon: CheckCircle2, dot: "bg-emerald-300" },
])

const resolvedCount = computed(() => summary.value?.counts.resolved ?? 0)

const teamTiles = computed(() => {
	const t = summary.value?.team?.by_status
	if (!t) return []
	return [
		{ status: "Received", label: "New", value: t.Received, icon: Inbox, tile: "from-rose-500 to-red-500", glow: "shadow-rose-500/30" },
		{ status: "In Progress", label: "In progress", value: t["In Progress"], icon: Hand, tile: "from-sky-500 to-blue-600", glow: "shadow-sky-500/30" },
		{
			status: "Solution Submitted",
			label: "Awaiting reporter",
			value: t["Solution Submitted"],
			icon: Sparkles,
			tile: "from-violet-500 to-purple-600",
			glow: "shadow-violet-500/30",
		},
		{ status: "Reopened", label: "Reopened", value: t.Reopened, icon: RotateCcw, tile: "from-amber-400 to-orange-500", glow: "shadow-amber-500/30" },
	]
})

const ideaTiles = computed(() => {
	const c = summary.value?.ideas
	if (!c) return []
	return [
		{ status: "new", label: "New ideas", value: c.new, icon: Sparkles, tile: "from-amber-400 to-orange-500", glow: "shadow-amber-500/30" },
		{ status: "selected", label: "Selected ideas", value: c.selected, icon: ThumbsUp, tile: "from-sky-500 to-blue-600", glow: "shadow-sky-500/30" },
		{ status: "rejected", label: "Rejected ideas", value: c.rejected, icon: XCircle, tile: "from-rose-500 to-red-500", glow: "shadow-rose-500/30" },
		{ status: "used", label: "Ideas used", value: c.used, icon: CheckCircle2, tile: "from-emerald-500 to-teal-600", glow: "shadow-emerald-500/30" },
	]
})

// Report App Issue: the developer / MD see every app request, everyone else their own
const appView = computed(() => (session.roles.md ? "all" : session.roles.developer ? "assigned" : "mine"))
const appTiles = computed(() => {
	const c = summary.value?.apps?.counts
	if (!c) return []
	return [
		{ key: "issues", label: "Open issues", value: c.issues, icon: Bug, query: { status: "open", request_type: "Issue" }, tile: "from-indigo-500 to-blue-600", glow: "shadow-indigo-500/30" },
		{ key: "features", label: "Feature requests", value: c.features, icon: Sparkles, query: { status: "open", request_type: "Feature Request" }, tile: "from-violet-500 to-purple-600", glow: "shadow-violet-500/30" },
		{ key: "awaiting", label: "Awaiting reporter", value: c.awaiting, icon: MessageSquareReply, query: { status: "awaiting" }, tile: "from-sky-500 to-cyan-600", glow: "shadow-sky-500/30" },
		{ key: "resolved", label: "Done", value: c.resolved, icon: CheckCircle2, query: { status: "resolved" }, tile: "from-emerald-500 to-teal-600", glow: "shadow-emerald-500/30" },
	]
})

const news = ref<AnnouncementCard[]>([])
async function loadNews() {
	try {
		const [imp, rec] = await Promise.all([announcementFeed("important"), announcementFeed("recent")])
		news.value = [...imp.rows, ...rec.rows].slice(0, 2)
	} catch {
		news.value = []
	}
}

/** the user's own latest ideas, listed apart from their problems */
const myIdeas = ref<SuggestionCard[] | null>(null)
async function loadIdeas() {
	try {
		myIdeas.value = (await listSuggestions({ scope: "mine", page_length: 5 })).rows
	} catch {
		myIdeas.value = []
	}
}

// tasks shortcut: my open tasks, plus the whole team's for management
const taskInfo = ref<{ mine: number; team: number } | null>(null)
async function loadTasks() {
	try {
		const b = await taskBoard()
		taskInfo.value = { mine: b.counts.mine, team: b.designations.reduce((n, d) => n + d.active, 0) }
	} catch {
		/* the shortcut still opens the screen */
	}
}

// street duty: today's duties of a mapped staff member, with the "Place reached" button
const duties = ref<MyDuty[]>([])
async function loadDuty() {
	if (!session.boot?.duty?.member) return
	try {
		duties.value = (await myDuties()).rows
	} catch {
		duties.value = []
	}
}

// management: today's duty worklist, each timing one tap away
const dutyBoard = ref<{ enabled: boolean; street: string; slots: DutySlot[] } | null>(null)
async function loadDutyBoard() {
	if (!session.boot?.duty?.manage) return
	try {
		const v = await dutyView()
		dutyBoard.value = { enabled: v.enabled, street: v.street_name, slots: v.slots }
	} catch {
		dutyBoard.value = null
	}
}
function slotTone(s: DutySlot) {
	if (s.counts?.absent_standing) return "bg-red-50 ring-red-200"
	if (s.phase === "open") return "bg-emerald-50 ring-emerald-200"
	if (s.phase === "over") return "bg-ink-50 ring-ink-200"
	return "bg-white ring-ink-200"
}
function slotStatus(s: DutySlot) {
	if (s.counts) {
		const absent = s.counts.absent_standing ? ` · ${s.counts.absent_standing} absent` : ""
		return `${s.counts.reached}/${s.counts.filled} reached${absent}`
	}
	if (s.phase === "over") return "Not allocated"
	return `List at ${timeOf(s.allocate_at)}`
}

async function load() {
	loadDuty()
	loadDutyBoard()
	loadNews()
	loadIdeas()
	loadTasks()
	error.value = ""
	try {
		summary.value = await mySummary()
	} catch (e) {
		error.value = (e as Error).message
	}
}
onMounted(load)
const ptr = usePullToRefresh(load)

/** staggered entrance for each block */
const enter = (i: number) => ({ animationDelay: `${i * 60}ms` })
</script>

<template>
	<div class="space-y-5 sm:space-y-6">
		<PullIndicator :distance="ptr.distance.value" :refreshing="ptr.refreshing.value" :threshold="ptr.threshold" />

		<!-- hero: greeting + my numbers -->
		<header
			class="relative overflow-hidden rounded-3xl bg-gradient-to-br from-brand-600 via-violet-600 to-fuchsia-500 p-5 text-white shadow-lg shadow-violet-500/25 motion-safe:animate-fade-up sm:p-7"
		>
			<!-- decorative blobs -->
			<span class="pointer-events-none absolute -right-10 -top-12 h-44 w-44 rounded-full bg-white/15 blur-2xl" aria-hidden="true" />
			<span class="pointer-events-none absolute -bottom-16 -left-10 h-48 w-48 rounded-full bg-sky-300/30 blur-3xl" aria-hidden="true" />
			<span class="pointer-events-none absolute right-6 top-6 h-3 w-3 rounded-full bg-amber-300 motion-safe:animate-bounce" aria-hidden="true" />
			<span class="pointer-events-none absolute right-16 top-14 h-2 w-2 rounded-full bg-pink-200" aria-hidden="true" />

			<div class="relative">
				<p class="text-[12px] font-medium uppercase tracking-wider text-white/75">{{ today }}</p>
				<h1 class="mt-1 text-2xl font-bold tracking-tight sm:text-3xl">
					{{ greeting }}{{ session.firstName ? `, ${session.firstName}` : "" }}
					<span class="inline-block motion-safe:animate-[wave_1.8s_ease-in-out_1]" aria-hidden="true">{{ greetingEmoji }}</span>
				</h1>
				<p class="mt-1.5 max-w-md text-[14px] leading-relaxed text-white/85">{{ nudge }}</p>

				<!-- my issue counts as glass tiles -->
				<div class="mt-5 grid grid-cols-3 gap-2 sm:gap-3" aria-label="My issues by status">
					<template v-if="summary">
						<RouterLink
							v-for="s in stats"
							:key="s.key"
							:to="{ name: 'issues', query: { view: 'mine', status: s.key } }"
							class="group rounded-2xl bg-white/15 p-3 ring-1 ring-white/20 backdrop-blur-sm transition hover:bg-white/25 active:scale-[.97] sm:p-4"
						>
							<span class="flex items-center gap-1.5 text-[12px] font-medium text-white/85">
								<span class="h-2 w-2 rounded-full" :class="s.dot" aria-hidden="true" />
								<span class="truncate">{{ s.label }}</span>
							</span>
							<span class="mt-1 flex items-end justify-between">
								<span class="text-2xl font-bold tabular-nums sm:text-3xl">{{ s.value }}</span>
								<component :is="s.icon" class="mb-1 h-4 w-4 text-white/60 transition group-hover:text-white" aria-hidden="true" />
							</span>
						</RouterLink>
					</template>
					<span v-for="i in 3" v-else :key="i" class="h-[74px] animate-pulse rounded-2xl bg-white/15 sm:h-[86px]" />
				</div>

				<p v-if="resolvedCount > 0" class="mt-3 text-[13px] text-white/90">
					🎉 {{ resolvedCount }} of your {{ resolvedCount === 1 ? "issue has" : "issues have" }} been resolved. Thank you for speaking up!
				</p>
			</div>
		</header>

		<section v-if="duties.length" class="space-y-2" aria-label="Your street duty today">
			<MyDutyCard v-for="d in duties" :key="d.row" :duty="d" compact map-link @changed="loadDuty" />
		</section>

		<!-- management: today's street duty worklist -->
		<section v-if="dutyBoard?.enabled" class="card overflow-hidden motion-safe:animate-fade-up" aria-labelledby="duty-board-heading">
			<RouterLink :to="{ name: 'duty' }" class="group flex items-center gap-3 border-b border-ink-100 p-4 transition hover:bg-ink-50">
				<span class="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl bg-amber-500 text-white shadow-sm">
					<MapPinned class="h-5 w-5" aria-hidden="true" />
				</span>
				<span class="min-w-0 flex-1">
					<span id="duty-board-heading" class="block text-[16px] font-bold text-ink-900">Street duty today</span>
					<span class="block truncate text-[13px] text-ink-500">{{ dutyBoard.street || "Duty worklist" }}</span>
				</span>
				<ArrowRight class="h-5 w-5 shrink-0 text-ink-400 transition group-hover:translate-x-1" aria-hidden="true" />
			</RouterLink>
			<div v-if="dutyBoard.slots.length" class="grid grid-cols-2 gap-2 p-3 sm:grid-cols-3 lg:grid-cols-4">
				<RouterLink
					v-for="s in dutyBoard.slots"
					:key="s.key"
					:to="{ name: 'duty', query: { slot: s.key } }"
					class="relative flex min-h-[4.5rem] flex-col justify-center rounded-xl px-3 py-2 ring-1 transition hover:ring-brand-400 active:scale-[.98]"
					:class="slotTone(s)"
				>
					<span v-if="s.phase === 'open'" class="absolute right-2 top-2 rounded-full bg-emerald-600 px-1.5 text-[9.5px] font-bold uppercase text-white">Now</span>
					<span class="block whitespace-nowrap text-[15px] font-bold tabular-nums text-ink-900">{{ s.time_label }}</span>
					<span class="block truncate text-[11.5px] text-ink-500">{{ s.slot_label }}</span>
					<span class="mt-0.5 block text-[11.5px] font-semibold" :class="s.counts?.absent_standing ? 'text-red-700' : s.phase === 'open' ? 'text-emerald-700' : 'text-ink-600'">{{ slotStatus(s) }}</span>
				</RouterLink>
			</div>
			<RouterLink v-else :to="{ name: 'duty-settings' }" class="flex items-center gap-2 p-4 text-[13.5px] font-semibold text-brand-700">
				No duty timings yet. Add them in duty settings <ChevronRight class="h-4 w-4" />
			</RouterLink>
		</section>

		<InstallCard />
		<PushCard />

		<!-- the two primary actions, each with its counts below it -->
		<section class="grid items-start gap-3 sm:grid-cols-2 sm:gap-4 xl:grid-cols-3" aria-label="Quick actions">
			<div class="space-y-3 rounded-[28px] border-2 border-rose-200 bg-rose-50/60 p-2.5 shadow-sm sm:p-3.5">
				<RouterLink
					:to="{ name: 'new', query: { mode: 'problem' } }"
					class="group relative flex items-center gap-4 overflow-hidden rounded-3xl bg-gradient-to-br from-rose-500 to-pink-600 p-5 text-white shadow-lg shadow-rose-500/25 transition hover:-translate-y-0.5 hover:shadow-xl active:scale-[.98] motion-safe:animate-fade-up"
					:style="enter(1)"
				>
					<AlertTriangle class="pointer-events-none absolute -bottom-5 -right-3 h-28 w-28 rotate-12 text-white/10" aria-hidden="true" />
					<span class="flex h-12 w-12 shrink-0 items-center justify-center rounded-2xl bg-white/20 ring-1 ring-white/30 transition group-hover:scale-110">
						<AlertTriangle class="h-6 w-6" aria-hidden="true" />
					</span>
					<span class="relative min-w-0 flex-1">
						<span class="block text-[17px] font-bold">Report a Problem</span>
						<span class="mt-0.5 block text-[13px] leading-relaxed text-white/85">
							A complaint, a classroom issue, or anything you're struggling with.
						</span>
					</span>
					<ArrowRight class="relative h-5 w-5 shrink-0 text-white/80 transition group-hover:translate-x-1" aria-hidden="true" />
				</RouterLink>

				<!-- management: the team's open issues -->
				<section v-if="summary?.team" class="space-y-3 motion-safe:animate-fade-up" :style="enter(3)" aria-labelledby="team-heading">
					<div class="flex items-center justify-between px-1.5">
						<h2 id="team-heading" class="flex items-center gap-2 text-[15px] font-semibold text-ink-900">
							<span class="flex h-7 w-7 items-center justify-center rounded-lg bg-gradient-to-br from-violet-500 to-fuchsia-500 text-white shadow-sm">
								<Users class="h-4 w-4" aria-hidden="true" />
							</span>
							Issues and Problems
						</h2>
						<RouterLink :to="{ name: 'issues', query: { view: 'all' } }" class="text-[13px] font-medium text-brand-700 hover:underline">
							See all
						</RouterLink>
					</div>
					<div class="grid grid-cols-2 gap-2.5 sm:gap-3">
						<RouterLink
							v-for="t in teamTiles"
							:key="t.status"
							:to="{ name: 'issues', query: { view: 'all', status: t.status } }"
							class="relative overflow-hidden rounded-2xl bg-gradient-to-br p-3.5 text-white shadow-md transition hover:-translate-y-0.5 hover:shadow-lg active:scale-[.97]"
							:class="[t.tile, t.glow]"
						>
							<component :is="t.icon" class="pointer-events-none absolute -bottom-2 -right-2 h-14 w-14 text-white/15" aria-hidden="true" />
							<span class="flex h-8 w-8 items-center justify-center rounded-xl bg-white/20">
								<component :is="t.icon" class="h-4 w-4" aria-hidden="true" />
							</span>
							<span class="relative mt-2 block text-2xl font-bold tabular-nums">{{ t.value }}</span>
							<span class="relative block truncate text-[12px] font-medium text-white/85">{{ t.label }}</span>
						</RouterLink>
					</div>
				</section>
			</div>
			<div class="space-y-3 rounded-[28px] border-2 border-amber-200 bg-amber-50/60 p-2.5 shadow-sm sm:p-3.5">
				<RouterLink
					:to="{ name: 'suggestion-new' }"
					class="group relative flex items-center gap-4 overflow-hidden rounded-3xl bg-gradient-to-br from-amber-400 to-orange-500 p-5 text-white shadow-lg shadow-amber-500/25 transition hover:-translate-y-0.5 hover:shadow-xl active:scale-[.98] motion-safe:animate-fade-up"
					:style="enter(2)"
				>
					<Lightbulb class="pointer-events-none absolute -bottom-5 -right-3 h-28 w-28 -rotate-12 text-white/15" aria-hidden="true" />
					<span class="flex h-12 w-12 shrink-0 items-center justify-center rounded-2xl bg-white/20 ring-1 ring-white/30 transition group-hover:scale-110">
						<Lightbulb class="h-6 w-6" aria-hidden="true" />
					</span>
					<span class="relative min-w-0 flex-1">
						<span class="block text-[17px] font-bold">Share an Idea</span>
						<span class="mt-0.5 block text-[13px] leading-relaxed text-white/90">
							Suggest an improvement and cost cutting ideas.
						</span>
					</span>
					<ArrowRight class="relative h-5 w-5 shrink-0 text-white/80 transition group-hover:translate-x-1" aria-hidden="true" />
				</RouterLink>

				<!-- ideas and suggestions by stage -->
				<section v-if="summary?.ideas" class="space-y-3 motion-safe:animate-fade-up" :style="enter(4)" aria-labelledby="ideas-heading">
					<div class="flex items-center justify-between px-1.5">
						<h2 id="ideas-heading" class="flex items-center gap-2 text-[15px] font-semibold text-ink-900">
							<span class="flex h-7 w-7 items-center justify-center rounded-lg bg-gradient-to-br from-amber-400 to-orange-500 text-white shadow-sm">
								<Lightbulb class="h-4 w-4" aria-hidden="true" />
							</span>
							Ideas and Suggestions
						</h2>
						<RouterLink :to="{ name: 'suggestions' }" class="text-[13px] font-medium text-brand-700 hover:underline">See all</RouterLink>
					</div>
					<div class="grid grid-cols-2 gap-2.5 sm:gap-3">
						<RouterLink
							v-for="t in ideaTiles"
							:key="t.status"
							:to="{ name: 'suggestions', query: { status: t.status } }"
							class="relative overflow-hidden rounded-2xl bg-gradient-to-br p-3.5 text-white shadow-md transition hover:-translate-y-0.5 hover:shadow-lg active:scale-[.97]"
							:class="[t.tile, t.glow]"
						>
							<component :is="t.icon" class="pointer-events-none absolute -bottom-2 -right-2 h-14 w-14 text-white/15" aria-hidden="true" />
							<span class="flex h-8 w-8 items-center justify-center rounded-xl bg-white/20">
								<component :is="t.icon" class="h-4 w-4" aria-hidden="true" />
							</span>
							<span class="relative mt-2 block text-2xl font-bold tabular-nums">{{ t.value }}</span>
							<span class="relative block truncate text-[12px] font-medium text-white/85">{{ t.label }}</span>
						</RouterLink>
					</div>
				</section>
			</div>
			<div class="space-y-3 rounded-[28px] border-2 border-indigo-200 bg-indigo-50/60 p-2.5 shadow-sm sm:col-span-2 sm:p-3.5 xl:col-span-1">
				<RouterLink
					:to="{ name: 'new', query: { mode: 'app' } }"
					class="group relative flex items-center gap-4 overflow-hidden rounded-3xl bg-gradient-to-br from-indigo-500 to-blue-600 p-5 text-white shadow-lg shadow-indigo-500/25 transition hover:-translate-y-0.5 hover:shadow-xl active:scale-[.98] motion-safe:animate-fade-up"
					:style="enter(3)"
				>
					<Smartphone class="pointer-events-none absolute -bottom-5 -right-3 h-28 w-28 rotate-12 text-white/10" aria-hidden="true" />
					<span class="flex h-12 w-12 shrink-0 items-center justify-center rounded-2xl bg-white/20 ring-1 ring-white/30 transition group-hover:scale-110">
						<Smartphone class="h-6 w-6" aria-hidden="true" />
					</span>
					<span class="relative min-w-0 flex-1">
						<span class="block text-[17px] font-bold">Report App Issue</span>
						<span class="mt-0.5 block text-[13px] leading-relaxed text-white/85">
							Something wrong in one of our apps, or a feature you need.
						</span>
					</span>
					<ArrowRight class="relative h-5 w-5 shrink-0 text-white/80 transition group-hover:translate-x-1" aria-hidden="true" />
				</RouterLink>

				<section v-if="summary?.apps" class="space-y-3 motion-safe:animate-fade-up" :style="enter(4)" aria-labelledby="apps-heading">
					<div class="flex items-center justify-between px-1.5">
						<h2 id="apps-heading" class="flex items-center gap-2 text-[15px] font-semibold text-ink-900">
							<span class="flex h-7 w-7 items-center justify-center rounded-lg bg-gradient-to-br from-indigo-500 to-blue-600 text-white shadow-sm">
								<Smartphone class="h-4 w-4" aria-hidden="true" />
							</span>
							{{ summary.apps.handles ? "App Issues and Requests" : "My App Issues" }}
						</h2>
						<RouterLink :to="{ name: 'issues', query: { view: appView, kind: 'app' } }" class="text-[13px] font-medium text-brand-700 hover:underline">
							See all
						</RouterLink>
					</div>
					<div class="grid grid-cols-2 gap-2.5 sm:grid-cols-4 sm:gap-3 xl:grid-cols-2">
						<RouterLink
							v-for="t in appTiles"
							:key="t.key"
							:to="{ name: 'issues', query: { view: appView, kind: 'app', ...t.query } }"
							class="relative overflow-hidden rounded-2xl bg-gradient-to-br p-3.5 text-white shadow-md transition hover:-translate-y-0.5 hover:shadow-lg active:scale-[.97]"
							:class="[t.tile, t.glow]"
						>
							<component :is="t.icon" class="pointer-events-none absolute -bottom-2 -right-2 h-14 w-14 text-white/15" aria-hidden="true" />
							<span class="flex h-8 w-8 items-center justify-center rounded-xl bg-white/20">
								<component :is="t.icon" class="h-4 w-4" aria-hidden="true" />
							</span>
							<span class="relative mt-2 block text-2xl font-bold tabular-nums">{{ t.value }}</span>
							<span class="relative block truncate text-[12px] font-medium text-white/85">{{ t.label }}</span>
						</RouterLink>
					</div>
				</section>
			</div>
		</section>

		<!-- tasks shortcut -->
		<RouterLink
			:to="{ name: 'tasks' }"
			class="group flex items-center gap-3.5 rounded-2xl bg-gradient-to-r from-sky-500 to-cyan-600 p-4 text-white shadow-md shadow-sky-500/20 transition hover:-translate-y-0.5 hover:shadow-lg active:scale-[.98] motion-safe:animate-fade-up"
			:style="enter(4)"
		>
			<span class="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl bg-white/20 ring-1 ring-white/30">
				<ClipboardList class="h-5 w-5" aria-hidden="true" />
			</span>
			<span class="min-w-0 flex-1">
				<span class="block text-[16px] font-bold">Tasks</span>
				<span class="block truncate text-[13px] text-white/90">
					<template v-if="!taskInfo">Who is working on what</template>
					<template v-else-if="session.roles.management">{{ taskInfo.team }} to do in all departments · {{ taskInfo.mine }} for you</template>
					<template v-else>{{ taskInfo.mine ? `${taskInfo.mine} for you to do` : "Nothing waiting for you" }}</template>
				</span>
			</span>
			<ArrowRight class="h-5 w-5 shrink-0 text-white/80 transition group-hover:translate-x-1" aria-hidden="true" />
		</RouterLink>

		<!-- management: issues nobody has picked up yet -->
		<section v-if="summary?.team?.waiting.length" class="motion-safe:animate-fade-up" :style="enter(5)" aria-label="Waiting to be picked up">
			<div class="card overflow-hidden border-rose-200">
				<div class="flex items-center gap-2 bg-gradient-to-r from-rose-50 to-orange-50 px-5 py-3">
					<span class="relative flex h-2.5 w-2.5">
						<span class="absolute inline-flex h-full w-full rounded-full bg-rose-400 opacity-75 motion-safe:animate-ping" />
						<span class="relative inline-flex h-2.5 w-2.5 rounded-full bg-rose-500" />
					</span>
					<h3 class="text-[14px] font-semibold text-rose-900">Waiting to be picked up</h3>
					<span class="ml-auto rounded-full bg-rose-500 px-2 py-0.5 text-[11px] font-bold text-white">{{ summary.team.waiting.length }}</span>
				</div>
				<div class="divide-y divide-ink-300 border-t border-rose-200">
					<IssueListItem v-for="issue in summary.team.waiting" :key="issue.name" :issue="issue" management show-reporter />
				</div>
			</div>
		</section>

		<section v-if="news.length" class="space-y-2.5 motion-safe:animate-fade-up" :style="enter(3)" aria-labelledby="news-heading">
			<div class="flex items-center justify-between">
				<h2 id="news-heading" class="flex items-center gap-2 text-[15px] font-semibold text-ink-900">
					<span class="flex h-7 w-7 items-center justify-center rounded-lg bg-gradient-to-br from-sky-400 to-blue-600 text-white shadow-sm">
						<Megaphone class="h-4 w-4" aria-hidden="true" />
					</span>
					Announcements
				</h2>
				<RouterLink :to="{ name: 'announcements' }" class="text-[13px] font-medium text-brand-700 hover:underline">See all</RouterLink>
			</div>
			<AnnouncementCardItem v-for="a in news" :key="a.name" :a="a" />
		</section>

		<div v-if="error" class="card">
			<EmptyState :icon="Inbox" title="Could not load your issues" :body="error">
				<AppButton variant="secondary" size="sm" @click="load">Try again</AppButton>
			</EmptyState>
		</div>

		<template v-else>
			<!-- solutions waiting for the reporter -->
			<section v-if="summary?.awaiting.length" class="card overflow-hidden border-violet-200 motion-safe:animate-fade-up" :style="enter(5)">
				<div class="flex items-center gap-2 bg-gradient-to-r from-violet-50 to-fuchsia-50 px-5 py-3">
					<MessageSquareReply class="h-4 w-4 text-violet-600" aria-hidden="true" />
					<h2 class="text-[14px] font-semibold text-violet-900">Please review these solutions</h2>
					<span class="ml-auto rounded-full bg-violet-500 px-2 py-0.5 text-[11px] font-bold text-white">{{ summary.awaiting.length }}</span>
				</div>
				<div class="divide-y divide-ink-300 border-t border-violet-200">
					<IssueListItem v-for="issue in summary.awaiting" :key="issue.name" :issue="issue" />
				</div>
			</section>

			<!-- recent problems -->
			<section class="card overflow-hidden motion-safe:animate-fade-up" :style="enter(6)" aria-labelledby="recent-problems-heading">
				<div class="flex items-center justify-between px-5 py-3.5">
					<h2 id="recent-problems-heading" class="flex items-center gap-2 text-[14px] font-semibold text-ink-900">
						<span class="flex h-7 w-7 items-center justify-center rounded-lg bg-gradient-to-br from-rose-500 to-pink-600 text-white shadow-sm">
							<AlertTriangle class="h-4 w-4" aria-hidden="true" />
						</span>
						Your recent problems
					</h2>
					<RouterLink
						v-if="summary?.recent.length"
						:to="{ name: 'issues', query: { view: 'mine' } }"
						class="text-[13px] font-medium text-brand-700 hover:underline"
						>View all</RouterLink
					>
				</div>
				<div v-if="!summary" class="space-y-3 px-5 pb-5">
					<SkeletonBlock v-for="i in 3" :key="i" class="h-14" />
				</div>
				<EmptyState
					v-else-if="!summary.recent.length"
					:icon="Inbox"
					title="No problems reported yet"
					body="When you report a problem, you can follow its progress here."
				/>
				<div v-else class="divide-y divide-ink-300 border-y border-ink-300">
					<IssueListItem v-for="issue in summary.recent" :key="issue.name" :issue="issue" />
				</div>
			</section>

			<!-- recent ideas, kept apart from problems -->
			<section class="card overflow-hidden motion-safe:animate-fade-up" :style="enter(7)" aria-labelledby="recent-ideas-heading">
				<div class="flex items-center justify-between px-5 py-3.5">
					<h2 id="recent-ideas-heading" class="flex items-center gap-2 text-[14px] font-semibold text-ink-900">
						<span class="flex h-7 w-7 items-center justify-center rounded-lg bg-gradient-to-br from-amber-400 to-orange-500 text-white shadow-sm">
							<Lightbulb class="h-4 w-4" aria-hidden="true" />
						</span>
						Your recent ideas
					</h2>
					<RouterLink
						v-if="myIdeas?.length"
						:to="{ name: 'suggestions', query: { scope: 'mine' } }"
						class="text-[13px] font-medium text-brand-700 hover:underline"
						>View all</RouterLink
					>
				</div>
				<div v-if="!myIdeas" class="space-y-3 px-5 pb-5">
					<SkeletonBlock v-for="i in 2" :key="i" class="h-14" />
				</div>
				<EmptyState
					v-else-if="!myIdeas.length"
					:icon="Lightbulb"
					title="No ideas shared yet"
					body="When you share an idea, you can follow its progress here."
				/>
				<div v-else class="divide-y divide-ink-300 border-y border-ink-300">
					<RouterLink
						v-for="idea in myIdeas"
						:key="idea.name"
						:to="{ name: 'suggestion', params: { name: idea.name } }"
						class="group block px-4 py-3.5 transition hover:bg-ink-50 sm:px-5"
					>
						<div class="flex items-start justify-between gap-3">
							<div class="min-w-0 flex-1">
								<div class="flex items-center gap-2 text-xs text-ink-500">
									<span class="font-mono">{{ idea.name }}</span>
									<template v-if="idea.category !== 'Other'">
										<span aria-hidden="true">·</span>
										<span>{{ idea.category }}</span>
									</template>
								</div>
								<p class="mt-1 truncate text-[14px] font-medium text-ink-900 group-hover:text-brand-700">{{ idea.title }}</p>
								<div class="mt-2 flex flex-wrap items-center gap-1.5">
									<SuggestionStatus :status="idea.status" />
								</div>
							</div>
							<p class="shrink-0 text-xs text-ink-500">{{ timeAgo(idea.creation) }}</p>
						</div>
					</RouterLink>
				</div>
			</section>
		</template>
	</div>
</template>
