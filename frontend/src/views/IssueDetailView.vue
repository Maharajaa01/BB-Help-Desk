<script setup lang="ts">
import { ArrowLeft, ChevronDown, Clock, Code2, FileQuestion, Info, Lock, ShieldAlert } from "lucide-vue-next"
import { computed, onMounted, ref } from "vue"

import { ApiError } from "@/api/client"
import { addComment, getIssue, rateIssue, reopenIssue } from "@/api/helpdesk"
import type { HistoryEntry, IssueDetail, IssueStatus } from "@/api/types"
import ChatClosedBar from "@/components/chat/ChatClosedBar.vue"
import ChatComposer, { type ChatPayload } from "@/components/chat/ChatComposer.vue"
import ChatThread from "@/components/chat/ChatThread.vue"
import IssueActions from "@/components/IssueActions.vue"
import IssueInfo from "@/components/IssueInfo.vue"
import ProjectField from "@/components/ProjectField.vue"
import AppButton from "@/components/ui/AppButton.vue"
import EmptyState from "@/components/ui/EmptyState.vue"
import PriorityBadge from "@/components/ui/PriorityBadge.vue"
import SkeletonBlock from "@/components/ui/SkeletonBlock.vue"
import StatusBadge from "@/components/ui/StatusBadge.vue"
import { useLiveChat } from "@/composables/useLiveChat"
import type { ChatEvent, ChatItem } from "@/lib/chat"
import { SATISFACTION_FACES, SATISFACTION_LABELS } from "@/lib/engagement"
import { appIcon } from "@/lib/apps"
import { formatDateTime } from "@/lib/format"
import { statusLabel } from "@/lib/labels"
import { useSession } from "@/stores/session"
import { useToasts } from "@/stores/toast"

const props = defineProps<{ name: string }>()

const session = useSession()
const toasts = useToasts()
const issue = ref<IssueDetail | null>(null)
const error = ref<ApiError | null>(null)
const loadedAt = ref(Date.now())
const showInfo = ref(false)

async function load() {
	try {
		issue.value = await getIssue(props.name)
		loadedAt.value = Date.now()
		error.value = null
	} catch (e) {
		// keep showing the chat if a background refresh fails; only a first load shows the error
		if (!issue.value) error.value = e instanceof ApiError ? e : new ApiError((e as Error).message)
	}
}
onMounted(load)

const management = computed(() => !!issue.value?.viewer.is_management)
const resolved = computed(() => issue.value?.status === "Resolved")
const isIdea = computed(() => issue.value?.priority === "Idea / Feedback")
const noun = computed(() => (isIdea.value ? "idea" : "issue"))
const has = (a: string) => !!issue.value?.viewer.actions.includes(a as never)
const backTo = computed(() => ({
	name: "issues",
	query: { view: issue.value && !issue.value.viewer.is_reporter && management.value ? "all" : "mine" },
}))

// ------------------------------------------------------------------ chat items
const COMMENT_BADGE: Record<string, string> = { "Progress Update": "Update", "Management Remark": "Internal remark" }

function eventFor(h: HistoryEntry, i: number): ChatEvent | null {
	const who = h.changed_by_name || "Someone"
	const base = { kind: "event" as const, id: `h${i}`, at: h.changed_on, note: h.remarks }
	const s = (v: string | null) => (v ? statusLabel(v as IssueStatus, management.value) : "")
	switch (h.event) {
		case "Created":
			return null
		case "Status Change":
			if (h.to_status === "Resolved") return { ...base, text: `${who} closed this ${noun.value}`, tone: "closed" }
			if (h.to_status === "Reopened") return { ...base, text: `${who} reopened this ${noun.value}`, tone: "reopened" }
			if (h.to_status === "In Progress") return { ...base, text: `${who} started working on it` }
			if (h.to_status === "Solution Submitted") return { ...base, text: `${who} proposed a solution` }
			return { ...base, text: `${who} moved it to ${s(h.to_status)}` }
		case "Assignment":
			return { ...base, text: h.remarks ? `${who}: ${h.remarks}` : `${who} updated the assignment`, note: null }
		case "Escalation":
			return { ...base, text: "Escalated to the MD" }
		case "Overdue":
			return { ...base, text: "Past its target time" }
		case "Review":
			return { ...base, text: `${who} reviewed this idea` }
		default:
			return { ...base, text: h.event }
	}
}

const items = computed<ChatItem[]>(() => {
	const i = issue.value
	if (!i) return []
	const me = session.boot?.user
	const out: ChatItem[] = [
		{
			kind: "message",
			id: "issue",
			at: i.creation,
			mine: i.viewer.is_reporter,
			author: i.reporter.name || "Reporter",
			text: i.description,
			attachments: i.attachments,
		},
	]
	for (const c of i.comments) {
		out.push({
			kind: "message",
			id: c.name,
			at: c.creation,
			mine: c.commented_by === me,
			author: c.commented_by_name || "Someone",
			badge: c.is_internal ? "Internal remark" : COMMENT_BADGE[c.comment_type],
			tone: c.is_internal ? "internal" : undefined,
			text: c.content,
			attachments: c.attachments,
		})
	}
	if (i.solution) {
		out.push({
			kind: "message",
			id: i.solution.name,
			at: i.solution.creation,
			mine: i.solution.commented_by === me,
			author: i.solution.commented_by_name || "Management",
			badge: "Proposed solution",
			tone: "solution",
			text: i.solution.content,
			attachments: i.solution.attachments,
		})
	}
	i.history.forEach((h, n) => {
		const e = eventFor(h, n)
		if (e) out.push(e)
	})
	return out
})

const chat = useLiveChat(load, () => items.value.length)

async function send(p: ChatPayload) {
	if (!issue.value) return
	await addComment(issue.value.name, p.text, p.attachments, p.internal)
	chat.followNext()
	await load()
}

// ------------------------------------------------------------------ closed chat
const closedText = computed(() => {
	const i = issue.value
	if (!i) return ""
	const by = i.closed_by ? ` by ${i.closed_by}` : ""
	return i.viewer.is_reporter
		? `Closed${by}. Not fixed? Reopen it and tell the team.`
		: `This ${noun.value} was closed${by}.`
})
const reopen = computed(() =>
	has("reopen") && resolved.value ? (reason: string) => reopenIssue(props.name, reason) : undefined,
)
const rating = ref(0)
async function rate(score: number) {
	rating.value = score
	try {
		await rateIssue(props.name, score)
		toasts.success("Thanks for the feedback!")
		await load()
	} catch (e) {
		rating.value = 0
		toasts.error("Could not save your rating", (e as Error).message)
	}
}
</script>

<template>
	<div class="-mb-8 lg:-mb-10">
		<RouterLink :to="backTo" class="hidden items-center gap-1 text-[13px] font-medium text-ink-500 hover:text-ink-800 lg:inline-flex">
			<ArrowLeft class="h-4 w-4" /> Back to issues
		</RouterLink>

		<!-- errors: a permission error and a missing record look the same, so nothing leaks -->
		<div v-if="error" class="card mt-4">
			<EmptyState
				v-if="error.isPermission || error.isNotFound"
				:icon="FileQuestion"
				title="This issue isn't available"
				body="It may not exist, or you may not have access to it."
			/>
			<EmptyState v-else :icon="ShieldAlert" title="Could not load this issue" :body="error.message">
				<AppButton variant="secondary" size="sm" @click="load">Try again</AppButton>
			</EmptyState>
		</div>

		<div v-else-if="!issue" class="mt-4 space-y-4" aria-busy="true">
			<SkeletonBlock class="h-8 w-3/4" />
			<SkeletonBlock class="ml-auto h-20 w-2/3 rounded-2xl" />
			<SkeletonBlock class="h-14 w-1/2 rounded-2xl" />
			<SkeletonBlock class="ml-auto h-10 w-1/3 rounded-2xl" />
		</div>

		<div v-else class="lg:mt-4 lg:grid lg:grid-cols-3 lg:gap-6">
			<div class="flex min-h-[calc(100dvh-7rem)] min-w-0 flex-col lg:col-span-2 lg:min-h-[calc(100dvh-6rem)]">
				<header>
					<div class="flex flex-wrap items-center gap-2 text-[13px] text-ink-500">
						<span class="font-mono">{{ issue.name }}</span>
						<span aria-hidden="true">·</span>
						<span v-if="issue.app_name" class="inline-flex items-center gap-1 font-medium text-indigo-700">
							<component :is="appIcon(issue.app_name)" class="h-3.5 w-3.5" aria-hidden="true" />{{ issue.app_name }} · {{ issue.request_type }}
						</span>
						<span v-else>{{ issue.issue_type }}</span>
					</div>
					<h1 class="mt-1 text-lg font-semibold leading-snug tracking-tight text-ink-900 sm:text-2xl">{{ issue.subject }}</h1>
					<ProjectField
						class="mt-2"
						kind="issue"
						:name="issue.name"
						:project="issue.project"
						:can-edit="issue.viewer.can_set_project"
						@changed="(p) => issue && (issue.project = p)"
					/>
					<div class="mt-2.5 flex flex-wrap items-center gap-2">
						<StatusBadge :status="issue.status" :management="management" />
						<PriorityBadge :priority="issue.priority" />
						<span v-if="issue.confidential" class="inline-flex items-center gap-1 rounded-full bg-ink-900 px-2 py-0.5 text-xs font-medium text-white">
							<Lock class="h-3 w-3" /> Confidential · MD only
						</span>
						<span v-else-if="issue.visibility === 'Software Developer'" class="inline-flex items-center gap-1 rounded-full bg-ink-900 px-2 py-0.5 text-xs font-medium text-white">
							<Code2 class="h-3 w-3" /> {{ issue.app_name ? "Software Developer & MD" : "Shared with Software Developer" }}
						</span>
						<span
							v-if="issue.is_overdue && !resolved"
							class="inline-flex items-center gap-1 rounded-full bg-red-50 px-2 py-0.5 text-xs font-medium text-red-700 ring-1 ring-inset ring-red-200"
						>
							<Clock class="h-3 w-3" /> Overdue
						</span>
						<span
							v-if="issue.escalation_level"
							class="inline-flex items-center gap-1 rounded-full bg-orange-50 px-2 py-0.5 text-xs font-medium text-orange-700 ring-1 ring-inset ring-orange-200"
						>
							Escalated to MD
						</span>
						<button
							type="button"
							class="ml-auto inline-flex items-center gap-1 rounded-full px-2.5 py-1 text-xs font-medium text-ink-600 ring-1 ring-ink-200 lg:hidden"
							:aria-expanded="showInfo"
							@click="showInfo = !showInfo"
						>
							<Info class="h-3.5 w-3.5" /> Details
							<ChevronDown class="h-3.5 w-3.5 transition" :class="showInfo && 'rotate-180'" />
						</button>
					</div>
				</header>

				<IssueInfo v-if="showInfo" class="mt-4 lg:hidden" :issue="issue" :loaded-at="loadedAt" />

				<IssueActions v-if="issue.viewer.actions.some((a) => a !== 'reopen' && a !== 'rate')" class="mt-4" :issue="issue" @changed="load" />

				<ChatThread class="mt-3 flex-1 pb-2" :items="items" />

				<ChatClosedBar v-if="resolved" :text="closedText" :reopen="reopen" :what="noun" @reopened="load">
					<!-- optional rating for an issue closed without a confirmation step -->
					<div v-if="has('rate')" class="mb-2 rounded-2xl bg-white p-3 text-center shadow-card ring-1 ring-ink-200">
						<p class="text-[13px] font-medium text-ink-800">How happy are you with how this was handled?</p>
						<div class="mt-2 flex justify-center gap-1.5" role="radiogroup" aria-label="Rating">
							<button
								v-for="(face, n) in SATISFACTION_FACES"
								:key="n"
								type="button"
								class="flex h-11 w-11 items-center justify-center rounded-full text-2xl transition hover:scale-110 active:scale-95"
								:class="rating === n + 1 ? 'bg-brand-50 ring-2 ring-brand-400' : 'hover:bg-ink-50'"
								:aria-label="SATISFACTION_LABELS[n]"
								:title="SATISFACTION_LABELS[n]"
								:disabled="!!rating"
								@click="rate(n + 1)"
							>
								{{ face }}
							</button>
						</div>
					</div>
					<template v-if="issue.viewer.can_add_internal" #after>
						<ChatComposer
							class="!static !mx-0 !bg-none !px-0 !pb-0 !pt-2"
							:send="send"
							:max-photos="session.boot?.limits?.comment_max_photos ?? 4"
							:voice-max-seconds="session.boot?.limits?.voice_max_seconds ?? 120"
							force-internal
						/>
					</template>
				</ChatClosedBar>
				<ChatComposer
					v-else-if="issue.viewer.can_comment"
					:send="send"
					:max-photos="session.boot?.limits?.comment_max_photos ?? 4"
					:voice-max-seconds="session.boot?.limits?.voice_max_seconds ?? 120"
					:allow-internal="issue.viewer.can_add_internal"
					:placeholder="management ? 'Reply to ' + (issue.reporter.name?.split(' ')[0] || 'the reporter') : 'Message the team'"
				/>
			</div>

			<aside class="hidden lg:block">
				<div class="sticky top-8">
					<IssueInfo :issue="issue" :loaded-at="loadedAt" />
					<p class="mt-3 text-center text-xs text-ink-400">Reported {{ formatDateTime(issue.creation) }}</p>
				</div>
			</aside>
		</div>
	</div>
</template>
