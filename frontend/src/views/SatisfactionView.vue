<script setup lang="ts">
import { Frown, MessageSquareHeart, RotateCcw, Smile, Star, ThumbsUp } from "lucide-vue-next"
import { computed, onMounted, reactive, ref, watch } from "vue"

import { managerPerformance, satisfactionDashboard } from "@/api/engagement"
import type { ManagerPerf, SatDashboard } from "@/api/engagement"
import StatTile from "@/components/StatTile.vue"
import BarList from "@/components/charts/BarList.vue"
import ColumnChart from "@/components/charts/ColumnChart.vue"
import EmptyState from "@/components/ui/EmptyState.vue"
import SkeletonBlock from "@/components/ui/SkeletonBlock.vue"
import { humanDuration } from "@/lib/format"
import { monthLabel, SATISFACTION_COLORS } from "@/lib/engagement"
import { useSession } from "@/stores/session"

const session = useSession()
const f = reactive({ department: "", date_from: "", date_to: "" })
const d = ref<SatDashboard | null>(null)
const perf = ref<ManagerPerf[] | null>(null)
const error = ref("")

async function load() {
	error.value = ""
	d.value = null
	perf.value = null
	const args = { department: f.department || undefined, date_from: f.date_from || undefined, date_to: f.date_to || undefined }
	try {
		;[d.value, perf.value] = await Promise.all([satisfactionDashboard(args), managerPerformance(args)])
	} catch (e) {
		error.value = (e as Error).message
	}
}
watch(f, load)
onMounted(load)

const pct = (n: number, total: number) => (total ? `${Math.round((n * 100) / total)}%` : "")
const score = (v: number | null) => (v === null || v === undefined ? "—" : v.toFixed(2))
const tiles = computed(() => {
	if (!d.value) return []
	const x = d.value
	return [
		{ label: "Average score (out of 5)", value: x.average === null ? "—" : x.average.toFixed(2), icon: Star, tone: "bg-amber-50 text-amber-600", hint: `${x.rated} rated` },
		{ label: "Satisfied (4–5)", value: x.satisfaction_percent === null ? "—" : `${x.satisfaction_percent}%`, icon: Smile, tone: "bg-brand-50 text-brand-600" },
		{ label: "Feedback responses", value: x.responses, icon: MessageSquareHeart, tone: "bg-ink-100 text-ink-600" },
		{ label: "Very satisfied", value: x.very_satisfied, icon: ThumbsUp, tone: "bg-brand-50 text-brand-700", hint: pct(x.very_satisfied, x.rated) },
		{ label: "Dissatisfied (1–2)", value: x.dissatisfied, icon: Frown, tone: "bg-orange-50 text-orange-700", hint: pct(x.dissatisfied, x.rated) },
		{ label: "Reopened issues", value: x.reopened_issues, icon: RotateCcw, tone: "bg-amber-50 text-amber-800" },
	]
})
</script>

<template>
	<div class="space-y-5">
		<header>
			<h1 class="page-title">Satisfaction analytics</h1>
			<p class="mt-1 text-[14px] text-ink-500">How staff rate the solutions they receive. Missing ratings are not counted as negative.</p>
		</header>
		<div class="grid grid-cols-2 gap-2 sm:grid-cols-3" role="group" aria-label="Filters">
			<select v-model="f.department" class="input col-span-2 h-10 py-0 sm:col-span-1" aria-label="Department">
				<option value="">All departments</option>
				<option v-for="x in session.boot?.options?.departments ?? []" :key="x" :value="x">{{ x }}</option>
			</select>
			<input v-model="f.date_from" type="date" class="input h-10 py-0" aria-label="From date" />
			<input v-model="f.date_to" type="date" class="input h-10 py-0" aria-label="To date" />
		</div>

		<div v-if="error" class="card"><EmptyState :icon="Star" title="Could not load analytics" :body="error" /></div>
		<template v-else-if="!d">
			<div class="grid grid-cols-2 gap-2 sm:grid-cols-3 lg:grid-cols-6"><SkeletonBlock v-for="i in 6" :key="i" class="h-[76px] rounded-2xl" /></div>
			<div class="grid gap-4 lg:grid-cols-2"><SkeletonBlock v-for="i in 4" :key="i" class="h-60 rounded-2xl" /></div>
		</template>
		<template v-else>
			<div class="grid grid-cols-2 gap-2 sm:grid-cols-3 lg:grid-cols-6"><StatTile v-for="t in tiles" :key="t.label" v-bind="t" /></div>

			<div class="grid gap-4 lg:grid-cols-2">
				<section class="card p-5">
					<h2 class="mb-1 text-[14px] font-semibold text-ink-900">Satisfaction distribution</h2>
					<p class="mb-4 text-xs text-ink-500">{{ d.rated }} rated responses</p>
					<BarList :items="d.distribution.map((x) => ({ label: `${x.score} · ${x.label}`, value: x.n, hint: x.n ? `${x.percent}%` : '' }))" :colors="SATISFACTION_COLORS" empty="No ratings yet" />
				</section>
				<section class="card p-5">
					<h2 class="mb-1 text-[14px] font-semibold text-ink-900">Monthly trend</h2>
					<p class="mb-4 text-xs text-ink-500">Average score per month (out of 5)</p>
					<ColumnChart
						:max="5"
						:items="d.monthly.map((m) => ({ label: monthLabel(m.month), value: m.average, tooltip: m.rated ? `${monthLabel(m.month)}: ${m.average} avg · ${m.rated} rated` : `${monthLabel(m.month)}: no ratings` }))"
						:format="(v) => v.toFixed(2)"
					/>
				</section>
				<section class="card p-5">
					<h2 class="mb-4 text-[14px] font-semibold text-ink-900">By department</h2>
					<BarList :max="5" :items="d.by_department.filter((r) => r.rated).map((r) => ({ label: r.label, value: r.average ?? 0, hint: `${r.rated} rated` }))" :format="(v) => v.toFixed(2)" empty="No ratings yet" />
				</section>
				<section class="card p-5">
					<h2 class="mb-4 text-[14px] font-semibold text-ink-900">By person who handled it</h2>
					<BarList :max="5" :items="d.by_manager.filter((r) => r.rated).map((r) => ({ label: r.label, value: r.average ?? 0, hint: `${r.rated} rated` }))" :format="(v) => v.toFixed(2)" empty="No ratings yet" />
				</section>
			</div>

			<section class="card p-5">
				<h2 class="text-[14px] font-semibold text-ink-900">Was the problem completely solved?</h2>
				<div class="mt-3 grid grid-cols-3 gap-2 text-center">
					<div class="rounded-xl bg-ink-50 p-3"><p class="text-lg font-semibold tabular-nums">{{ d.problem_solved.Yes }}</p><p class="text-xs text-ink-500">Yes</p></div>
					<div class="rounded-xl bg-ink-50 p-3"><p class="text-lg font-semibold tabular-nums">{{ d.problem_solved.Partially }}</p><p class="text-xs text-ink-500">Partially</p></div>
					<div class="rounded-xl bg-ink-50 p-3"><p class="text-lg font-semibold tabular-nums">{{ d.problem_solved.No }}</p><p class="text-xs text-ink-500">No</p></div>
				</div>
			</section>

			<section class="card overflow-hidden" aria-labelledby="perf">
				<div class="border-b border-ink-100 px-5 py-3">
					<h2 id="perf" class="text-[14px] font-semibold text-ink-900">Manager performance</h2>
					<p class="text-xs text-ink-500">Listed by name. Read workload and timings together with satisfaction — not a ranking.</p>
				</div>
				<div v-if="!perf?.length" class="p-6 text-center text-[13px] text-ink-500">No assigned issues in this period.</div>
				<div v-else class="overflow-x-auto">
					<table class="w-full min-w-[720px] text-left text-[13px]">
						<thead class="bg-ink-50/60 text-xs text-ink-500">
							<tr>
								<th class="px-4 py-2.5 font-medium">Name</th>
								<th class="px-4 py-2.5 text-right font-medium">Handled</th>
								<th class="px-4 py-2.5 text-right font-medium">Avg first response</th>
								<th class="px-4 py-2.5 text-right font-medium">Avg resolution</th>
								<th class="px-4 py-2.5 text-right font-medium">Reopened</th>
								<th class="px-4 py-2.5 text-right font-medium">Responses</th>
								<th class="px-4 py-2.5 text-right font-medium">Avg score</th>
								<th class="px-4 py-2.5 text-right font-medium">Positive</th>
							</tr>
						</thead>
						<tbody class="divide-y divide-ink-100 tabular-nums">
							<tr v-for="p in perf" :key="p.user">
								<td class="px-4 py-2.5 font-medium text-ink-900">{{ p.name }}</td>
								<td class="px-4 py-2.5 text-right">{{ p.handled }}<span class="text-ink-400"> ({{ p.resolved }} resolved)</span></td>
								<td class="px-4 py-2.5 text-right">{{ p.avg_first_response ? humanDuration(p.avg_first_response) : "—" }}</td>
								<td class="px-4 py-2.5 text-right">{{ p.avg_resolution ? humanDuration(p.avg_resolution) : "—" }}</td>
								<td class="px-4 py-2.5 text-right">{{ p.reopened }}</td>
								<td class="px-4 py-2.5 text-right">{{ p.responses }}</td>
								<td class="px-4 py-2.5 text-right">{{ score(p.average) }}</td>
								<td class="px-4 py-2.5 text-right">{{ p.positive }}</td>
							</tr>
						</tbody>
					</table>
				</div>
			</section>
		</template>
	</div>
</template>
