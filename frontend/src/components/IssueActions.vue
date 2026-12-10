<script setup lang="ts">
/**
 * Management actions on an issue (accept, assign, close, review) and the reporter's pending
 * solution feedback. Replies happen in the chat; reopening a closed issue is in the chat's
 * closed bar. Buttons come from viewer.actions (server-computed) and are re-checked there.
 */
import { CheckCircle2, Hand, Lightbulb, UserPlus } from "lucide-vue-next"
import { computed, ref } from "vue"

import { acceptIssue, assignIssue, closeIssue, reviewIdea } from "@/api/helpdesk"
import type { IssueDetail, ReviewStatus } from "@/api/types"
import { useToasts } from "@/stores/toast"

import Celebrate from "./Celebrate.vue"
import SatisfactionFeedback from "./SatisfactionFeedback.vue"
import AppButton from "./ui/AppButton.vue"
import BottomSheet from "./ui/BottomSheet.vue"
import UserAvatar from "./ui/UserAvatar.vue"

const props = defineProps<{ issue: IssueDetail }>()
const emit = defineEmits<{ changed: [] }>()

const toasts = useToasts()
const has = (a: string) => props.issue.viewer.actions.includes(a as never)
const isIdea = computed(() => props.issue.priority === "Idea / Feedback")
const managementActions = computed(() => ["accept", "assign", "close", "review", "close_idea"].some(has))

type Sheet = "" | "close" | "assign" | "review"
const sheet = ref<Sheet>("")
const busy = ref(false)
const celebrate = ref(false)

// form state
const note = ref("")
const assignee = ref("")
const reviewStatus = ref<ReviewStatus>("Reviewed")
const closeIdea = ref(false)

const REVIEW_OPTIONS: { value: ReviewStatus; label: string }[] = [
	{ value: "Reviewed", label: "Reviewed" },
	{ value: "Planned", label: "Planned" },
	{ value: "Implemented", label: "Implemented" },
	{ value: "Not Planned", label: "Not planned" },
]

function open(s: Sheet) {
	note.value = ""
	assignee.value = ""
	closeIdea.value = false
	reviewStatus.value = (props.issue.review?.status as ReviewStatus) || "Reviewed"
	if (reviewStatus.value === "Pending Review") reviewStatus.value = "Reviewed"
	sheet.value = s
}

async function run(fn: () => Promise<unknown>, success: string, opts: { party?: boolean } = {}) {
	busy.value = true
	try {
		await fn()
		sheet.value = ""
		toasts.success(success)
		if (opts.party) celebrate.value = true
		emit("changed")
	} catch (e) {
		toasts.error("That didn't work", (e as Error).message)
	} finally {
		busy.value = false
	}
}

const accept = () => run(() => acceptIssue(props.issue.name), "You're now handling this issue")
const sendClose = () =>
	run(() => closeIssue(props.issue.name, note.value.trim() || undefined), `${isIdea.value ? "Idea" : "Issue"} closed. ${props.issue.reporter.name || "The reporter"} has been told.`, {
		party: true,
	})
const sendAssign = () =>
	run(() => assignIssue(props.issue.name, assignee.value, note.value.trim() || undefined), "Assignment updated")
const sendReview = () =>
	run(
		() => reviewIdea(props.issue.name, reviewStatus.value, note.value.trim(), closeIdea.value),
		closeIdea.value ? "Idea closed" : "Review saved",
	)
function feedbackDone(accepted: boolean) {
	if (accepted) celebrate.value = true
	emit("changed")
}
</script>

<template>
	<div>
		<!-- reporter: solution waiting -> satisfaction feedback -->
		<SatisfactionFeedback v-if="has('confirm')" :issue="issue.name" :cycle="issue.cycle" @done="feedbackDone" />

		<!-- management -->
		<section v-if="managementActions" class="card p-3" :class="has('confirm') ? 'mt-4' : ''" aria-label="Actions">
			<div class="flex flex-wrap gap-2">
				<AppButton v-if="has('accept')" size="sm" :loading="busy && !sheet" @click="accept"><Hand class="h-4 w-4" /> Accept</AppButton>
				<AppButton v-if="has('assign')" size="sm" variant="secondary" @click="open('assign')"><UserPlus class="h-4 w-4" /> Assign</AppButton>
				<AppButton v-if="has('review')" size="sm" variant="secondary" @click="open('review')"><Lightbulb class="h-4 w-4" /> Review</AppButton>
				<AppButton v-if="has('close')" size="sm" :variant="has('accept') ? 'secondary' : 'primary'" class="ml-auto" @click="open('close')">
					<CheckCircle2 class="h-4 w-4" /> Close {{ isIdea ? "idea" : "issue" }}
				</AppButton>
			</div>
			<p v-if="issue.status === 'Solution Submitted'" class="mt-2.5 text-[13px] text-ink-500">
				Waiting for {{ issue.reporter.name || "the reporter" }} to confirm the solution.
			</p>
		</section>

		<!-- sheets -->
		<BottomSheet :open="sheet === 'close'" :title="`Close this ${isIdea ? 'idea' : 'issue'}?`" @close="sheet = ''">
			<form class="space-y-3" @submit.prevent="sendClose">
				<textarea
					v-model="note"
					rows="3"
					maxlength="2000"
					class="input"
					placeholder="What was done? (optional, shown in the chat)"
					aria-label="Closing note"
				/>
				<p class="text-[13px] text-ink-500">
					{{ issue.reporter.name || "The reporter" }} will be told, and can reopen it if the problem isn't fixed.
				</p>
				<AppButton type="submit" block size="lg" :loading="busy"><CheckCircle2 class="h-4 w-4" /> Close {{ isIdea ? "idea" : "issue" }}</AppButton>
			</form>
		</BottomSheet>

		<BottomSheet :open="sheet === 'assign'" title="Assign to" @close="sheet = ''">
			<form class="space-y-3" @submit.prevent="sendAssign">
				<div class="max-h-[40dvh] space-y-1 overflow-y-auto" role="radiogroup" aria-label="People">
					<label
						v-for="p in issue.assignees ?? []"
						:key="p.user"
						class="flex cursor-pointer items-center gap-3 rounded-xl px-3 py-2.5"
						:class="assignee === p.user ? 'bg-brand-50 ring-1 ring-brand-200' : 'hover:bg-ink-50'"
					>
						<input v-model="assignee" type="radio" :value="p.user" class="sr-only" />
						<UserAvatar :name="p.name || p.user" />
						<span class="min-w-0 flex-1 truncate text-[14px] text-ink-900">{{ p.name || p.user }}</span>
						<span v-if="issue.assigned_to?.user === p.user" class="text-xs text-ink-500">Current</span>
					</label>
					<p v-if="!issue.assignees?.length" class="py-4 text-center text-[13px] text-ink-500">No one else can take this issue.</p>
				</div>
				<input v-model="note" maxlength="2000" class="input" placeholder="Note (optional)" aria-label="Note" />
				<AppButton
					type="submit"
					block
					size="lg"
					:loading="busy"
					:disabled="!assignee || assignee === issue.assigned_to?.user"
					>Assign</AppButton
				>
			</form>
		</BottomSheet>

		<BottomSheet :open="sheet === 'review'" title="Review this idea" @close="sheet = ''">
			<form class="space-y-3" @submit.prevent="sendReview">
				<div class="grid grid-cols-2 gap-2" role="radiogroup" aria-label="Outcome">
					<label
						v-for="o in REVIEW_OPTIONS"
						:key="o.value"
						class="flex h-11 cursor-pointer items-center justify-center rounded-xl border text-[14px] font-medium"
						:class="reviewStatus === o.value ? 'border-brand-500 bg-brand-50 text-brand-800' : 'border-ink-200 text-ink-700'"
					>
						<input v-model="reviewStatus" type="radio" :value="o.value" class="sr-only" />{{ o.label }}
					</label>
				</div>
				<textarea v-model="note" rows="3" maxlength="2000" class="input" placeholder="Notes for the person who shared it (optional)" aria-label="Notes" />
				<label v-if="has('close_idea')" class="flex items-center gap-2.5 text-[14px] text-ink-700">
					<input v-model="closeIdea" type="checkbox" class="h-5 w-5 rounded border-ink-300 text-brand-600" />
					Close this idea (mark as resolved)
				</label>
				<AppButton type="submit" block size="lg" :loading="busy">Save review</AppButton>
			</form>
		</BottomSheet>
		<Celebrate :show="celebrate" @done="celebrate = false" />
	</div>
</template>
