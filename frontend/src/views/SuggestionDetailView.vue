<script setup lang="ts">
import { ArrowLeft, CheckCircle2, EyeOff, FileQuestion, MessageSquareReply, PartyPopper, Settings2, ShieldCheck } from "lucide-vue-next"
import { computed, onMounted, ref } from "vue"

import { ApiError } from "@/api/client"
import {
	commentSuggestion,
	getSuggestion,
	hideSuggestion,
	reopenSuggestion,
	SUGGESTION_STATUSES,
	updateSuggestionStatus,
} from "@/api/engagement"
import type { SuggestionDetail, SuggestionStatus as Status } from "@/api/engagement"
import AttachmentGallery from "@/components/AttachmentGallery.vue"
import ProjectField from "@/components/ProjectField.vue"
import Celebrate from "@/components/Celebrate.vue"
import ChatClosedBar from "@/components/chat/ChatClosedBar.vue"
import ChatComposer, { type ChatPayload } from "@/components/chat/ChatComposer.vue"
import ChatThread from "@/components/chat/ChatThread.vue"
import PullIndicator from "@/components/PullIndicator.vue"
import SuggestionStatus from "@/components/SuggestionStatus.vue"
import AppButton from "@/components/ui/AppButton.vue"
import BottomSheet from "@/components/ui/BottomSheet.vue"
import EmptyState from "@/components/ui/EmptyState.vue"
import SkeletonBlock from "@/components/ui/SkeletonBlock.vue"
import UserAvatar from "@/components/ui/UserAvatar.vue"
import { useLiveChat } from "@/composables/useLiveChat"
import { usePullToRefresh } from "@/composables/usePullToRefresh"
import type { ChatItem } from "@/lib/chat"
import { timeAgo } from "@/lib/format"
import { useConfirm } from "@/stores/confirm"
import { useSession } from "@/stores/session"
import { useToasts } from "@/stores/toast"

const props = defineProps<{ name: string }>()
const session = useSession()
const toasts = useToasts()
const confirm = useConfirm()
const s = ref<SuggestionDetail | null>(null)
const error = ref<ApiError | null>(null)
const celebrate = ref(false)

async function load() {
	try {
		const first = !s.value
		s.value = await getSuggestion(props.name)
		error.value = null
		if (first && s.value.implemented && s.value.mine) celebrate.value = true
	} catch (e) {
		if (!s.value) error.value = e instanceof ApiError ? e : new ApiError((e as Error).message)
	}
}
onMounted(load)
const ptr = usePullToRefresh(load)

// chat
const items = computed<ChatItem[]>(() => {
	if (!s.value) return []
	const out: ChatItem[] = s.value.comments.map((c) => ({
		kind: "message",
		id: c.name,
		at: c.creation,
		mine: c.mine,
		author: c.commented_by_name,
		badge: c.is_management ? "Management" : c.by_author && !c.mine ? "Author" : undefined,
		text: c.content,
		attachments: c.attachments ?? [],
	}))
	s.value.history.forEach((h, i) => {
		const base = { kind: "event" as const, id: `h${i}`, at: h.changed_on, note: h.remarks }
		const who = h.changed_by_name
		if (h.event === "Created") return
		if (h.event === "Status Change" && h.to_status === "Closed") out.push({ ...base, text: `${who} closed this idea`, tone: "closed" })
		else if (h.event === "Status Change" && h.from_status === "Closed")
			out.push({ ...base, text: `${who} reopened this idea`, tone: "reopened" })
		else if (h.event === "Status Change") out.push({ ...base, text: `${who} moved it to ${h.to_status}` })
		else if (h.event === "Response") out.push({ ...base, text: `${who} responded` })
		else if (h.event === "Hidden") out.push({ ...base, text: `${who} hid it from staff` })
		else if (h.event === "Shown") out.push({ ...base, text: `${who} showed it to staff` })
	})
	return out
})
const chat = useLiveChat(load, () => items.value.length, 10_000)
async function send(p: ChatPayload) {
	if (!s.value) return
	await commentSuggestion(s.value.name, p.text, p.attachments)
	chat.followNext()
	await load()
}
const closed = computed(() => s.value?.status === "Closed")
const closedBy = computed(() => {
	const h = [...(s.value?.history ?? [])].reverse().find((x) => x.to_status === "Closed")
	return h?.changed_by_name
})
const reopen = computed(() => (s.value?.can_reopen ? (reason: string) => reopenSuggestion(props.name, reason) : undefined))
async function closeIdea() {
	if (!s.value) return
	const ok = await confirm.ask({
		title: "Close this idea?",
		body: "The person who shared it can reopen it if they want to continue.",
		confirmLabel: "Close",
	})
	if (!ok) return
	try {
		await updateSuggestionStatus(s.value.name, "Closed")
		toasts.success("Idea closed")
		await load()
	} catch (e) {
		toasts.error("Could not close", (e as Error).message)
	}
}

// management
const sheet = ref(false)
const newStatus = ref<Status>("Under Review")
const remarks = ref("")
const saving = ref(false)
function openManage() {
	if (!s.value) return
	newStatus.value = s.value.status
	remarks.value = ""
	sheet.value = true
}
async function saveStatus() {
	if (!s.value) return
	saving.value = true
	try {
		await updateSuggestionStatus(s.value.name, newStatus.value, remarks.value.trim() || undefined)
		sheet.value = false
		toasts.success("Suggestion updated", "The person who shared it has been told.")
		await load()
	} catch (e) {
		toasts.error("Could not update", (e as Error).message)
	} finally {
		saving.value = false
	}
}
async function toggleHidden() {
	if (!s.value) return
	const hide = !s.value.hidden
	if (hide && !(await confirm.ask({ title: "Hide from staff?", body: "Staff won't see it on the board. The author still can.", confirmLabel: "Hide" }))) return
	try {
		await hideSuggestion(s.value.name, hide)
		await load()
	} catch (e) {
		toasts.error("Could not update", (e as Error).message)
	}
}

const needsRemark = computed(() => newStatus.value === "Rejected")
</script>

<template>
	<div class="mx-auto max-w-3xl -mb-8 lg:-mb-10">
		<PullIndicator :distance="ptr.distance.value" :refreshing="ptr.refreshing.value" :threshold="ptr.threshold" />
		<RouterLink :to="{ name: 'suggestions' }" class="hidden items-center gap-1 text-[13px] font-medium text-ink-500 hover:text-ink-800 lg:inline-flex">
			<ArrowLeft class="h-4 w-4" /> All ideas
		</RouterLink>

		<div v-if="error" class="card mt-4">
			<EmptyState :icon="FileQuestion" title="This idea isn't available" :body="error.isNotFound || error.isPermission ? 'It may have been removed, or it isn\'t shared with you.' : error.message" />
		</div>
		<div v-else-if="!s" class="mt-4 space-y-4" aria-busy="true">
			<SkeletonBlock class="h-8 w-3/4" /><SkeletonBlock class="h-40" /><SkeletonBlock class="h-24" />
		</div>

		<template v-else>
			<div v-if="s.implemented" class="mb-4 flex items-center gap-3 rounded-2xl border border-emerald-200 bg-emerald-50 p-4 text-emerald-900 lg:mt-4">
				<PartyPopper class="h-6 w-6 shrink-0 text-emerald-600" />
				<p class="text-[14px] font-medium">
					{{ s.mine ? "Your idea has been implemented! Thank you for helping us improve." : "This idea has been implemented. Thank you for helping us improve!" }}
				</p>
			</div>

			<header class="lg:mt-4">
				<div class="flex flex-wrap items-center gap-2 text-[13px] text-ink-500">
					<span class="font-mono">{{ s.name }}</span><template v-if="s.category !== 'Other'"><span aria-hidden="true">·</span><span>{{ s.category }}</span></template>
				</div>
				<h1 class="mt-1.5 text-xl font-semibold leading-snug tracking-tight text-ink-900 sm:text-2xl">{{ s.title }}</h1>
				<ProjectField
					class="mt-2"
					kind="idea"
					:name="s.name"
					:project="s.project ? { name: s.project, project_name: s.project_name ?? null } : null"
					:can-edit="s.can_set_project"
					@changed="(p) => s && Object.assign(s, { project: p?.name ?? null, project_name: p?.project_name ?? null })"
				/>
				<div class="mt-3 flex flex-wrap items-center gap-2">
					<SuggestionStatus :status="s.status" />
					<span v-if="s.visibility === 'Anonymous to Other Staff'" class="inline-flex items-center gap-1 rounded-full bg-ink-100 px-2 py-0.5 text-xs text-ink-600"><EyeOff class="h-3 w-3" /> Anonymous to staff</span>
					<span v-if="s.visibility === 'Management Only'" class="inline-flex items-center gap-1 rounded-full bg-ink-100 px-2 py-0.5 text-xs text-ink-600"><ShieldCheck class="h-3 w-3" /> Management only</span>
					<span v-if="s.hidden" class="inline-flex items-center gap-1 rounded-full bg-amber-50 px-2 py-0.5 text-xs text-amber-800"><EyeOff class="h-3 w-3" /> Hidden from staff</span>
				</div>
			</header>

			<section class="card mt-5 p-5 sm:p-6">
				<div class="mb-4 flex items-center gap-2.5">
					<UserAvatar :name="s.author.anonymous && !s.can_manage && !s.mine ? '?' : s.author.name" />
					<div class="min-w-0 text-[13px]">
						<p class="font-medium text-ink-900">
							{{ s.mine ? "You" : s.author.name }}<span v-if="s.can_manage && s.author.anonymous" class="ml-1.5 text-xs font-normal text-ink-500">(anonymous to staff)</span>
						</p>
						<p class="text-ink-500">{{ timeAgo(s.creation) }}</p>
					</div>
				</div>
				<p class="whitespace-pre-wrap break-words text-[15px] leading-relaxed text-ink-800">{{ s.description }}</p>
				<AttachmentGallery v-if="s.attachments.length" class="mt-4" :attachments="s.attachments" />
			</section>

			<section v-if="s.response" class="card mt-4 overflow-hidden border-brand-200">
				<div class="flex items-center gap-2 border-b border-brand-100 bg-brand-50/60 px-5 py-3">
					<MessageSquareReply class="h-4 w-4 text-brand-600" />
					<h2 class="text-[14px] font-semibold text-brand-900">Management response</h2>
					<span class="ml-auto text-xs text-brand-700/80">{{ timeAgo(s.response.at) }}</span>
				</div>
				<p class="whitespace-pre-wrap p-5 text-[14px] leading-relaxed text-ink-800">{{ s.response.content }}</p>
			</section>

			<section v-if="s.can_manage" class="card mt-4 flex flex-wrap items-center gap-2 p-4">
				<p class="mr-auto text-xs font-medium uppercase tracking-wide text-ink-500">Review</p>
				<AppButton variant="secondary" size="sm" @click="toggleHidden"><EyeOff class="h-4 w-4" /> {{ s.hidden ? "Show to staff" : "Hide" }}</AppButton>
				<AppButton size="sm" variant="secondary" @click="openManage"><Settings2 class="h-4 w-4" /> Update status</AppButton>
				<AppButton v-if="!closed" size="sm" @click="closeIdea"><CheckCircle2 class="h-4 w-4" /> Close</AppButton>
			</section>

			<section class="mt-6" aria-labelledby="disc">
				<h2 id="disc" class="section-title">Discussion</h2>
				<ChatThread class="pb-2" :items="items" empty-text="No messages yet. Start the conversation." />
			</section>

			<ChatClosedBar
				v-if="closed"
				:text="s.can_reopen ? `Closed${closedBy ? ' by ' + closedBy : ''}. Want to continue? Reopen it.` : `This idea was closed${closedBy ? ' by ' + closedBy : ''}.`"
				:reopen="reopen"
				what="idea"
				@reopened="load"
			>
				<template v-if="s.can_comment" #after>
					<ChatComposer
						class="!static !mx-0 !bg-none !px-0 !pb-0 !pt-2"
						:send="send"
						:max-photos="4"
						:voice-max-seconds="session.boot?.limits?.voice_max_seconds ?? 120"
						placeholder="Message"
					/>
				</template>
			</ChatClosedBar>
			<ChatComposer
				v-else-if="s.can_comment"
				:send="send"
				:max-photos="4"
				:voice-max-seconds="session.boot?.limits?.voice_max_seconds ?? 120"
				placeholder="Write a message"
			/>

			<BottomSheet :open="sheet" title="Update suggestion" @close="sheet = false">
				<form class="space-y-3" @submit.prevent="saveStatus">
					<p class="text-[13px] text-ink-500">Judge feasibility and impact.</p>
					<div class="grid grid-cols-2 gap-2" role="radiogroup" aria-label="Status">
						<label
							v-for="st in SUGGESTION_STATUSES"
							:key="st"
							class="flex h-11 cursor-pointer items-center justify-center rounded-xl border text-[14px] font-medium"
							:class="newStatus === st ? 'border-brand-500 bg-brand-50 text-brand-800' : 'border-ink-200 text-ink-700'"
						>
							<input v-model="newStatus" type="radio" :value="st" class="sr-only" />{{ st }}
						</label>
					</div>
					<textarea v-model="remarks" rows="3" maxlength="2000" class="input" :placeholder="needsRemark ? 'Reason (required, shared with the author)' : 'Response to the author (optional)'" aria-label="Remarks" />
					<AppButton type="submit" block size="lg" :loading="saving" :disabled="(needsRemark && !remarks.trim()) || (newStatus === s.status && !remarks.trim())">Save</AppButton>
				</form>
			</BottomSheet>
			<Celebrate :show="celebrate" @done="celebrate = false" />
		</template>
	</div>
</template>
