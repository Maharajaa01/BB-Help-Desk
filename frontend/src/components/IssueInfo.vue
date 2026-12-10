<script setup lang="ts">
/** Facts about an issue: people, timing, feedback and review. Sits beside the chat (or folded on phones). */
import { CalendarClock, Lightbulb } from "lucide-vue-next"
import { computed, onBeforeUnmount, onMounted, ref } from "vue"

import type { IssueDetail } from "@/api/types"
import UserAvatar from "@/components/ui/UserAvatar.vue"
import { SATISFACTION_FACES, SATISFACTION_LABELS } from "@/lib/engagement"
import { formatDate, formatDateTime, humanDuration, parseDate } from "@/lib/format"

const props = defineProps<{ issue: IssueDetail; loadedAt: number }>()

const now = ref(Date.now())
let timer = 0
onMounted(() => (timer = window.setInterval(() => (now.value = Date.now()), 30_000)))
onBeforeUnmount(() => window.clearInterval(timer))

const resolved = computed(() => props.issue.status === "Resolved")
const elapsed = computed(() =>
	resolved.value ? props.issue.elapsed_seconds : props.issue.elapsed_seconds + (now.value - props.loadedAt) / 1000,
)
const dueState = computed(() => {
	const due = parseDate(props.issue.due_by)
	if (!due || resolved.value) return null
	const left = (due.getTime() - now.value) / 1000
	return { overdue: !!props.issue.is_overdue || left < 0, left }
})
</script>

<template>
	<div class="space-y-4">
		<section class="card divide-y divide-ink-100 text-[13px]">
			<div class="p-4">
				<p class="text-xs text-ink-500">Reported by</p>
				<div class="mt-2 flex items-center gap-2.5">
					<UserAvatar :name="issue.reporter.name" size="md" />
					<div class="min-w-0">
						<p class="truncate font-medium text-ink-900">{{ issue.reporter.name }}</p>
						<p v-if="issue.reporter.designation" class="truncate text-xs text-ink-500">{{ issue.reporter.designation }}</p>
					</div>
				</div>
			</div>
			<div class="p-4">
				<p class="text-xs text-ink-500">Handled by</p>
				<div v-if="issue.assigned_to" class="mt-2 flex items-center gap-2.5">
					<UserAvatar :name="issue.assigned_to.name" size="md" />
					<p class="truncate font-medium text-ink-900">{{ issue.assigned_to.name }}</p>
				</div>
				<p v-else class="mt-1 text-ink-500">Not assigned yet</p>
			</div>
			<dl class="grid grid-cols-[auto,1fr] gap-x-4 gap-y-2.5 p-4">
				<template v-if="issue.helpdesk_class">
					<dt class="text-ink-500">Class</dt>
					<dd class="truncate text-right text-ink-800">{{ issue.helpdesk_class }}</dd>
				</template>
				<dt class="text-ink-500">Created</dt>
				<dd class="text-right text-ink-800">{{ formatDateTime(issue.creation) }}</dd>
				<dt class="text-ink-500">{{ resolved ? "Resolved in" : "Open for" }}</dt>
				<dd class="text-right font-medium tabular-nums text-ink-900">{{ humanDuration(elapsed) }}</dd>
				<template v-if="issue.first_response_time">
					<dt class="text-ink-500">First response</dt>
					<dd class="text-right tabular-nums text-ink-800">{{ humanDuration(issue.first_response_time) }}</dd>
				</template>
			</dl>
			<div v-if="dueState" class="flex items-center gap-2 p-4" :class="dueState.overdue ? 'text-red-700' : 'text-ink-600'">
				<CalendarClock class="h-4 w-4 shrink-0" aria-hidden="true" />
				<span v-if="dueState.overdue">Past the target of {{ formatDateTime(issue.due_by) }}</span>
				<span v-else>Target: within {{ humanDuration(dueState.left) }}</span>
			</div>
		</section>

		<section v-if="issue.feedback?.length" class="card p-4 text-[13px]" aria-labelledby="fb-hist">
			<p id="fb-hist" class="font-medium text-ink-900">Feedback</p>
			<ol class="mt-2 space-y-2.5">
				<li v-for="f in issue.feedback" :key="f.cycle" class="rounded-lg bg-ink-50 px-3 py-2">
					<p class="flex items-center gap-1.5">
						<span aria-hidden="true">{{ f.score ? SATISFACTION_FACES[f.score - 1] : "" }}</span>
						<span :class="f.verdict === 'Solution OK' ? 'text-emerald-700' : 'text-amber-700'">{{ f.verdict === "Solution OK" ? "Accepted" : "Reopened" }}</span>
						<span class="text-ink-400">· round {{ f.cycle }}</span>
					</p>
					<p class="text-xs text-ink-500">
						<template v-if="f.score">{{ SATISFACTION_LABELS[f.score - 1] }}</template><template v-if="f.problem_solved"> · Solved: {{ f.problem_solved }}</template>
					</p>
					<p v-if="f.feedback" class="mt-1 whitespace-pre-wrap text-ink-700">“{{ f.feedback }}”</p>
				</li>
			</ol>
		</section>

		<section v-if="issue.review" class="card p-4 text-[13px]">
			<p class="flex items-center gap-1.5 font-medium text-ink-900">
				<Lightbulb class="h-4 w-4 text-amber-500" aria-hidden="true" /> Weekly review
			</p>
			<p class="mt-1.5 text-ink-600">
				{{ issue.review.status || "Pending Review" }}
				<template v-if="issue.review.review_date"> · {{ formatDate(issue.review.review_date) }}</template>
			</p>
			<p v-if="issue.review.notes" class="mt-2 whitespace-pre-wrap text-ink-700">{{ issue.review.notes }}</p>
		</section>
	</div>
</template>
