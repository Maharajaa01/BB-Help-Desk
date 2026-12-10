<script setup lang="ts">
import { BarChart3, Megaphone, Plus, Search } from "lucide-vue-next"
import { onMounted, ref, watch } from "vue"

import { manageAnnouncements } from "@/api/engagement"
import type { AnnouncementCard, Paged } from "@/api/engagement"
import AppButton from "@/components/ui/AppButton.vue"
import EmptyState from "@/components/ui/EmptyState.vue"
import SegmentedControl from "@/components/ui/SegmentedControl.vue"
import SkeletonBlock from "@/components/ui/SkeletonBlock.vue"
import { formatDate } from "@/lib/format"
import { PRIORITY_TONE } from "@/lib/engagement"

const status = ref("")
const search = ref("")
const data = ref<Paged<AnnouncementCard> | null>(null)
const error = ref("")
async function load(more = false) {
	error.value = ""
	if (!more) data.value = null
	try {
		const res = await manageAnnouncements(status.value || undefined, search.value.trim() || undefined, more && data.value ? data.value.rows.length : 0)
		data.value = more && data.value ? { ...res, rows: [...data.value.rows, ...res.rows] } : res
	} catch (e) {
		error.value = (e as Error).message
	}
}
let t = 0
watch(status, () => load())
watch(search, () => {
	window.clearTimeout(t)
	t = window.setTimeout(() => load(), 300)
})
onMounted(load)
const STATUS_TONE: Record<string, string> = {
	Draft: "bg-ink-100 text-ink-600",
	Published: "bg-emerald-50 text-emerald-700",
	Expired: "bg-amber-50 text-amber-800",
	Archived: "bg-ink-200 text-ink-700",
}
</script>

<template>
	<div class="space-y-4">
		<header class="flex flex-wrap items-end justify-between gap-3">
			<div>
				<h1 class="page-title">Manage announcements</h1>
				<p class="mt-1 text-[14px] text-ink-500">Drafts, published news and who has read them.</p>
			</div>
			<div class="flex gap-2">
				<RouterLink :to="{ name: 'announcement-report' }" custom v-slot="{ navigate }">
					<AppButton variant="secondary" @click="navigate"><BarChart3 class="h-4 w-4" /> Report</AppButton>
				</RouterLink>
				<RouterLink :to="{ name: 'announcement-new' }" custom v-slot="{ navigate }">
					<AppButton @click="navigate"><Plus class="h-4 w-4" /> New</AppButton>
				</RouterLink>
			</div>
		</header>
		<div class="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
			<SegmentedControl
				v-model="status"
				:options="[
					{ value: '', label: 'All' },
					{ value: 'Draft', label: 'Drafts' },
					{ value: 'Published', label: 'Published' },
					{ value: 'Expired', label: 'Expired' },
					{ value: 'Archived', label: 'Archived' },
				]"
				label="Status"
			/>
			<div class="relative sm:w-64">
				<Search class="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-400" />
				<input v-model="search" type="search" class="input h-10 py-0 pl-9" placeholder="Search" aria-label="Search" />
			</div>
		</div>

		<div v-if="error" class="card"><EmptyState :icon="Megaphone" title="Could not load" :body="error" /></div>
		<div v-else-if="!data" class="space-y-2"><SkeletonBlock v-for="i in 4" :key="i" class="h-20 rounded-2xl" /></div>
		<div v-else-if="!data.rows.length" class="card"><EmptyState :icon="Megaphone" title="No announcements yet" body="Create one to share news with your team." /></div>
		<ul v-else class="space-y-2">
			<li v-for="a in data.rows" :key="a.name">
				<RouterLink :to="{ name: 'announcement', params: { name: a.name } }" class="card flex flex-col gap-3 p-4 transition hover:border-ink-300 sm:flex-row sm:items-center">
					<div class="min-w-0 flex-1">
						<div class="flex flex-wrap items-center gap-1.5 text-xs">
							<span class="rounded-full px-2 py-0.5 font-medium" :class="STATUS_TONE[a.status]">{{ a.status }}</span>
							<span v-if="a.priority !== 'Normal'" class="rounded-full px-2 py-0.5 font-medium ring-1 ring-inset" :class="PRIORITY_TONE[a.priority]">{{ a.priority }}</span>
							<span class="text-ink-500">{{ a.target_audience }} · {{ formatDate(a.publish_date) || "not scheduled" }}</span>
						</div>
						<p class="mt-1 truncate text-[15px] font-semibold text-ink-900">{{ a.title }}</p>
					</div>
					<div v-if="a.stats" class="grid w-full grid-cols-3 gap-3 text-center text-xs sm:w-72">
						<div><p class="text-[15px] font-semibold tabular-nums text-ink-900">{{ a.stats.target }}</p><p class="text-ink-500">Audience</p></div>
						<div><p class="text-[15px] font-semibold tabular-nums text-ink-900">{{ a.stats.view_percent }}%</p><p class="text-ink-500">Viewed</p></div>
						<div>
							<p class="text-[15px] font-semibold tabular-nums text-ink-900">{{ a.require_acknowledgement ? `${a.stats.ack_percent}%` : "—" }}</p>
							<p class="text-ink-500">Acknowledged</p>
						</div>
					</div>
				</RouterLink>
			</li>
		</ul>
		<div v-if="data && data.rows.length < data.total" class="text-center"><AppButton size="sm" variant="secondary" @click="load(true)">Load more</AppButton></div>
	</div>
</template>
