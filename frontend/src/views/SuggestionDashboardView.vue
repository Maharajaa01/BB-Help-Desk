<script setup lang="ts">
import { CheckCircle2, ClipboardList, Hammer, Lightbulb, Search as SearchIcon, ThumbsUp, Trophy } from "lucide-vue-next"
import { computed, onMounted, reactive, ref, watch } from "vue"

import { SUGGESTION_CATEGORIES, SUGGESTION_STATUSES, suggestionDashboard } from "@/api/engagement"
import type { SuggestionDashboard } from "@/api/engagement"
import StatTile from "@/components/StatTile.vue"
import SuggestionCardItem from "@/components/SuggestionCard.vue"
import BarList from "@/components/charts/BarList.vue"
import ColumnChart from "@/components/charts/ColumnChart.vue"
import EmptyState from "@/components/ui/EmptyState.vue"
import SkeletonBlock from "@/components/ui/SkeletonBlock.vue"
import { monthLabel } from "@/lib/engagement"
import { useSession } from "@/stores/session"

const session = useSession()
const f = reactive({ category: "", department: "", status: "", date_from: "", date_to: "" })
const d = ref<SuggestionDashboard | null>(null)
const error = ref("")

async function load() {
	error.value = ""
	d.value = null
	try {
		d.value = await suggestionDashboard({
			category: f.category || undefined,
			department: f.department || undefined,
			status: f.status || undefined,
			date_from: f.date_from || undefined,
			date_to: f.date_to || undefined,
		})
	} catch (e) {
		error.value = (e as Error).message
	}
}
watch(f, load)
onMounted(load)

const tiles = computed(() =>
	d.value
		? [
				{ label: "Total suggestions", value: d.value.total, icon: Lightbulb, tone: "bg-amber-50 text-amber-600" },
				{ label: "Under review", value: d.value.by_status["Under Review"], icon: SearchIcon, tone: "bg-sky-50 text-sky-600" },
				{ label: "Approved", value: d.value.by_status.Approved, icon: ThumbsUp, tone: "bg-brand-50 text-brand-600" },
				{ label: "In progress", value: d.value.by_status["In Progress"], icon: Hammer, tone: "bg-violet-50 text-violet-600" },
				{ label: "Implemented", value: d.value.by_status.Implemented, icon: CheckCircle2, tone: "bg-emerald-50 text-emerald-600" },
				{ label: "Implementation rate", value: `${d.value.implementation_rate}%`, icon: ClipboardList, tone: "bg-ink-100 text-ink-600" },
			]
		: [],
)
</script>

<template>
	<div class="space-y-5">
		<header>
			<h1 class="page-title">Suggestions review</h1>
			<p class="mt-1 text-[14px] text-ink-500">Decide on feasibility and impact.</p>
		</header>

		<div class="grid grid-cols-2 gap-2 sm:grid-cols-5" role="group" aria-label="Filters">
			<select v-model="f.category" class="input h-10 py-0" aria-label="Category">
				<option value="">All categories</option>
				<option v-for="c in SUGGESTION_CATEGORIES" :key="c" :value="c">{{ c }}</option>
			</select>
			<select v-model="f.department" class="input h-10 py-0" aria-label="Department">
				<option value="">All departments</option>
				<option v-for="x in session.boot?.options?.departments ?? []" :key="x" :value="x">{{ x }}</option>
			</select>
			<select v-model="f.status" class="input h-10 py-0" aria-label="Status">
				<option value="">All statuses</option>
				<option v-for="s in SUGGESTION_STATUSES" :key="s" :value="s">{{ s }}</option>
			</select>
			<input v-model="f.date_from" type="date" class="input h-10 py-0" aria-label="From date" />
			<input v-model="f.date_to" type="date" class="input h-10 py-0" aria-label="To date" />
		</div>

		<div v-if="error" class="card"><EmptyState :icon="Lightbulb" title="Could not load the dashboard" :body="error" /></div>
		<template v-else-if="!d">
			<div class="grid grid-cols-2 gap-2 sm:grid-cols-3 lg:grid-cols-6"><SkeletonBlock v-for="i in 6" :key="i" class="h-[76px] rounded-2xl" /></div>
			<div class="grid gap-4 lg:grid-cols-2"><SkeletonBlock v-for="i in 4" :key="i" class="h-64 rounded-2xl" /></div>
		</template>
		<template v-else>
			<div class="grid grid-cols-2 gap-2 sm:grid-cols-3 lg:grid-cols-6">
				<StatTile v-for="t in tiles" :key="t.label" v-bind="t" />
			</div>

			<section class="card" aria-labelledby="top-ideas">
				<div class="flex items-center gap-2 border-b border-ink-100 px-5 py-3">
					<Trophy class="h-4 w-4 text-amber-600" />
					<h2 id="top-ideas" class="text-[14px] font-semibold text-ink-900">Latest open ideas</h2>
				</div>
				<div v-if="d.top.length" class="space-y-2.5 p-3 sm:p-4">
					<SuggestionCardItem v-for="s in d.top" :key="s.name" :s="s" />
				</div>
				<p v-else class="p-6 text-center text-[13px] text-ink-500">No open ideas match these filters.</p>
			</section>

			<div class="grid gap-4 lg:grid-cols-2">
				<section class="card p-5">
					<h2 class="mb-4 text-[14px] font-semibold text-ink-900">Suggestions by month</h2>
					<ColumnChart :items="d.monthly.map((m) => ({ label: monthLabel(m.month), value: m.n, tooltip: `${monthLabel(m.month)}: ${m.n} new, ${m.implemented} implemented` }))" />
				</section>
				<section class="card p-5">
					<h2 class="mb-4 text-[14px] font-semibold text-ink-900">Implementation rate</h2>
					<div class="flex items-end gap-2">
						<span class="text-4xl font-semibold tabular-nums text-ink-900">{{ d.implementation_rate }}%</span>
						<span class="pb-1 text-[13px] text-ink-500">{{ d.by_status.Implemented }} of {{ d.total }} implemented</span>
					</div>
					<div class="mt-4 h-2.5 overflow-hidden rounded-full bg-ink-100">
						<div class="h-full rounded-full bg-emerald-600" :style="{ width: `${d.implementation_rate}%` }" />
					</div>
					<BarList class="mt-5" :items="Object.entries(d.by_status).map(([label, value]) => ({ label, value }))" />
				</section>
				<section class="card p-5">
					<h2 class="mb-4 text-[14px] font-semibold text-ink-900">By category</h2>
					<BarList :items="d.by_category.map((r) => ({ label: r.label, value: r.n }))" />
				</section>
				<section class="card p-5">
					<h2 class="mb-4 text-[14px] font-semibold text-ink-900">By department</h2>
					<BarList :items="d.by_department.map((r) => ({ label: r.label, value: r.n }))" />
				</section>
			</div>
			<RouterLink :to="{ name: 'suggestions' }" class="inline-block text-[13px] font-medium text-brand-700 hover:underline">
				Open the full list →
			</RouterLink>
		</template>
	</div>
</template>
