<script setup lang="ts">
import { BarChart3, Lightbulb, Plus, Search } from "lucide-vue-next"
import { computed, onMounted, ref, watch } from "vue"
import { useRoute, useRouter } from "vue-router"

import { listSuggestions, SUGGESTION_CATEGORIES, SUGGESTION_STATUSES } from "@/api/engagement"
import type { Paged, SuggestionCard } from "@/api/engagement"
import PullIndicator from "@/components/PullIndicator.vue"
import SuggestionCardItem from "@/components/SuggestionCard.vue"
import AppButton from "@/components/ui/AppButton.vue"
import EmptyState from "@/components/ui/EmptyState.vue"
import SegmentedControl from "@/components/ui/SegmentedControl.vue"
import SkeletonBlock from "@/components/ui/SkeletonBlock.vue"
import { usePullToRefresh } from "@/composables/usePullToRefresh"
import { useSession } from "@/stores/session"

const PAGE = 20
/** the home-screen idea tiles link here with one of these */
const STATUS_GROUPS = [
	{ value: "new", label: "New ideas" },
	{ value: "selected", label: "Selected ideas" },
	{ value: "rejected", label: "Rejected ideas" },
	{ value: "used", label: "Ideas used" },
]
const route = useRoute()
const router = useRouter()
const session = useSession()

const q = (k: string) => (typeof route.query[k] === "string" ? (route.query[k] as string) : "")
const scope = computed({ get: () => (q("scope") || "all") as "all" | "mine", set: (v) => upd({ scope: v === "all" ? undefined : v }) })
const status = computed({ get: () => q("status"), set: (v) => upd({ status: v || undefined }) })
const category = computed({ get: () => q("category"), set: (v) => upd({ category: v || undefined }) })
const search = ref(q("q"))
function upd(patch: Record<string, string | undefined>) {
	router.replace({ query: { ...route.query, ...patch } })
}
let t = 0
watch(search, (v) => {
	window.clearTimeout(t)
	t = window.setTimeout(() => upd({ q: v.trim() || undefined }), 300)
})

const data = ref<Paged<SuggestionCard> | null>(null)
const error = ref("")
const loadingMore = ref(false)
let ctrl: AbortController | null = null

async function load(more = false) {
	error.value = ""
	ctrl?.abort()
	ctrl = new AbortController()
	if (!more) data.value = null
	else loadingMore.value = true
	try {
		const res = await listSuggestions(
			{
				scope: scope.value,
				status: status.value || undefined,
				category: category.value || undefined,
				search: q("q") || undefined,
				start: more && data.value ? data.value.rows.length : 0,
				page_length: PAGE,
			},
			ctrl.signal,
		)
		data.value = more && data.value ? { ...res, rows: [...data.value.rows, ...res.rows] } : res
	} catch (e) {
		if ((e as Error).name !== "AbortError") error.value = (e as Error).message
	} finally {
		loadingMore.value = false
	}
}
watch(() => route.query, () => route.name === "suggestions" && load(), { deep: true })
onMounted(load)
const ptr = usePullToRefresh(load)
const filtered = computed(() => !!(status.value || category.value || q("q")))
</script>

<template>
	<div class="space-y-4">
		<PullIndicator :distance="ptr.distance.value" :refreshing="ptr.refreshing.value" :threshold="ptr.threshold" />
		<header class="flex flex-wrap items-end justify-between gap-3">
			<div>
				<h1 class="page-title">Suggestions &amp; Ideas</h1>
				<p class="mt-1 text-[14px] text-ink-500">Share improvements and cost cutting ideas for the academy.</p>
			</div>
			<div class="flex gap-2">
				<RouterLink v-if="session.roles.management" :to="{ name: 'suggestion-review' }" custom v-slot="{ navigate }">
					<AppButton variant="secondary" @click="navigate"><BarChart3 class="h-4 w-4" /> Review</AppButton>
				</RouterLink>
				<RouterLink :to="{ name: 'suggestion-new' }" custom v-slot="{ navigate }">
					<AppButton @click="navigate"><Plus class="h-4 w-4" /> <span class="hidden sm:inline">Share an idea</span><span class="sm:hidden">New</span></AppButton>
				</RouterLink>
			</div>
		</header>

		<div class="flex flex-col gap-2.5">
			<div class="flex flex-wrap items-center justify-between gap-2">
				<SegmentedControl
					v-model="scope"
					:options="[
						{ value: 'all', label: 'All ideas' },
						{ value: 'mine', label: 'My ideas' },
					]"
					label="Which ideas"
				/>
			</div>
			<div class="grid grid-cols-2 gap-2 sm:grid-cols-4">
				<div class="relative col-span-2">
					<Search class="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-400" />
					<input v-model="search" type="search" class="input h-10 py-0 pl-9" placeholder="Search ideas" aria-label="Search ideas" />
				</div>
				<select v-model="category" class="input h-10 py-0" aria-label="Category">
					<option value="">Any category</option>
					<option v-for="c in SUGGESTION_CATEGORIES" :key="c" :value="c">{{ c }}</option>
				</select>
				<select v-model="status" class="input h-10 py-0" aria-label="Status">
					<option value="">Any status</option>
					<optgroup label="Stage">
						<option v-for="g in STATUS_GROUPS" :key="g.value" :value="g.value">{{ g.label }}</option>
					</optgroup>
					<optgroup label="Status">
						<option v-for="s in SUGGESTION_STATUSES" :key="s" :value="s">{{ s }}</option>
					</optgroup>
				</select>
			</div>
		</div>

		<div v-if="error" class="card">
			<EmptyState :icon="Lightbulb" title="Could not load suggestions" :body="error">
				<AppButton variant="secondary" size="sm" @click="load()">Try again</AppButton>
			</EmptyState>
		</div>
		<div v-else-if="!data" class="space-y-2.5">
			<SkeletonBlock v-for="i in 4" :key="i" class="h-28 rounded-2xl" />
		</div>
		<div v-else-if="!data.rows.length" class="card">
			<EmptyState
				:icon="Lightbulb"
				:title="filtered ? 'No ideas match these filters' : scope === 'mine' ? 'You haven\'t shared an idea yet' : 'No ideas yet'"
				:body="filtered ? 'Try clearing a filter.' : 'Good ideas start small. Share the first one!'"
			>
				<RouterLink v-if="!filtered" :to="{ name: 'suggestion-new' }" custom v-slot="{ navigate }">
					<AppButton size="sm" @click="navigate"><Plus class="h-4 w-4" /> Share an idea</AppButton>
				</RouterLink>
			</EmptyState>
		</div>
		<template v-else>
			<div class="space-y-2.5">
				<SuggestionCardItem v-for="s in data.rows" :key="s.name" :s="s" />
			</div>
			<div class="flex items-center justify-between text-[13px] text-ink-500">
				<span>{{ data.rows.length }} of {{ data.total }}</span>
				<AppButton v-if="data.rows.length < data.total" variant="secondary" size="sm" :loading="loadingMore" @click="load(true)">Load more</AppButton>
			</div>
		</template>
	</div>
</template>
