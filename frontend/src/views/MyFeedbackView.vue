<script setup lang="ts">
import { ArrowRight, MessageSquareHeart, Sparkles } from "lucide-vue-next"
import { onMounted, ref } from "vue"

import { myFeedback } from "@/api/engagement"
import type { MyFeedback } from "@/api/engagement"
import EmptyState from "@/components/ui/EmptyState.vue"
import SkeletonBlock from "@/components/ui/SkeletonBlock.vue"
import { formatDate, timeAgo } from "@/lib/format"
import { SATISFACTION_FACES, SATISFACTION_LABELS } from "@/lib/engagement"

const data = ref<MyFeedback | null>(null)
const error = ref("")
onMounted(async () => {
	try {
		data.value = await myFeedback()
	} catch (e) {
		error.value = (e as Error).message
	}
})
</script>

<template>
	<div class="mx-auto max-w-2xl space-y-5">
		<header>
			<h1 class="page-title">My feedback</h1>
			<p class="mt-1 text-[14px] text-ink-500">Your ratings of the solutions you received.</p>
		</header>
		<div v-if="error" class="card"><EmptyState :icon="MessageSquareHeart" title="Could not load" :body="error" /></div>
		<div v-else-if="!data" class="space-y-2"><SkeletonBlock v-for="i in 3" :key="i" class="h-20 rounded-2xl" /></div>
		<template v-else>
			<section v-if="data.waiting.length" class="card overflow-hidden border-violet-200">
				<div class="flex items-center gap-2 border-b border-violet-100 bg-violet-50/60 px-5 py-3">
					<Sparkles class="h-4 w-4 text-violet-600" />
					<h2 class="text-[14px] font-semibold text-violet-900">Waiting for your feedback</h2>
				</div>
				<RouterLink v-for="w in data.waiting" :key="w.name" :to="{ name: 'issue', params: { name: w.name } }" class="flex items-center gap-3 border-b border-ink-100 px-5 py-3 last:border-0 hover:bg-ink-50">
					<div class="min-w-0 flex-1">
						<p class="truncate text-[14px] font-medium text-ink-900">{{ w.subject }}</p>
						<p class="text-xs text-ink-500">{{ w.name }} · solution {{ timeAgo(w.solution_submitted_at) }}<template v-if="w.assigned_to_name"> by {{ w.assigned_to_name }}</template></p>
					</div>
					<ArrowRight class="h-4 w-4 text-ink-300" />
				</RouterLink>
			</section>

			<div v-if="!data.rows.length && !data.waiting.length" class="card">
				<EmptyState :icon="MessageSquareHeart" title="No feedback yet" body="When the team sends you a solution, you can rate it here." />
			</div>
			<ul v-else-if="data.rows.length" class="space-y-2">
				<li v-for="(r, i) in data.rows" :key="i">
					<RouterLink :to="{ name: 'issue', params: { name: r.issue } }" class="card flex items-start gap-3 p-4 hover:border-ink-300">
						<span class="text-2xl" :aria-label="r.score ? SATISFACTION_LABELS[r.score - 1] : 'No rating'">{{ r.score ? SATISFACTION_FACES[r.score - 1] : "—" }}</span>
						<div class="min-w-0 flex-1">
							<p class="truncate text-[14px] font-medium text-ink-900">{{ r.subject }}</p>
							<p class="text-xs text-ink-500">
								{{ r.issue }}<template v-if="r.cycle > 1"> · round {{ r.cycle }}</template> · {{ formatDate(r.submitted_on) }}
							</p>
							<p class="mt-1 text-xs">
								<span :class="r.verdict === 'Solution OK' ? 'text-emerald-700' : 'text-amber-700'">{{ r.verdict === "Solution OK" ? "Accepted" : "Reopened" }}</span>
								<template v-if="r.problem_solved"> · Solved: {{ r.problem_solved }}</template>
								<template v-if="r.score"> · {{ SATISFACTION_LABELS[r.score - 1] }}</template>
							</p>
							<p v-if="r.feedback" class="mt-1 line-clamp-2 text-[13px] text-ink-600">“{{ r.feedback }}”</p>
						</div>
					</RouterLink>
				</li>
			</ul>
		</template>
	</div>
</template>
