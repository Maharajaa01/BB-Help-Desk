<script setup lang="ts">
import { Archive, Megaphone, Plus, Search, Settings2 } from "lucide-vue-next"
import { computed, onMounted, ref, watch } from "vue"

import { announcementFeed } from "@/api/engagement"
import type { AnnouncementCard, Paged } from "@/api/engagement"
import AnnouncementCardItem from "@/components/AnnouncementCard.vue"
import PullIndicator from "@/components/PullIndicator.vue"
import AppButton from "@/components/ui/AppButton.vue"
import EmptyState from "@/components/ui/EmptyState.vue"
import SkeletonBlock from "@/components/ui/SkeletonBlock.vue"
import { usePullToRefresh } from "@/composables/usePullToRefresh"
import { useSession } from "@/stores/session"

const session = useSession()
const search = ref("")
const important = ref<AnnouncementCard[] | null>(null)
const recent = ref<Paged<AnnouncementCard> | null>(null)
const archived = ref<Paged<AnnouncementCard> | null>(null)
const showArchived = ref(false)
const error = ref("")

async function load() {
	error.value = ""
	try {
		const q = search.value.trim() || undefined
		const [a, b] = await Promise.all([announcementFeed("important", q), announcementFeed("recent", q)])
		important.value = a.rows
		recent.value = b
		if (showArchived.value) archived.value = await announcementFeed("archived", q)
	} catch (e) {
		error.value = (e as Error).message
	}
}
async function more() {
	if (!recent.value) return
	const res = await announcementFeed("recent", search.value.trim() || undefined, recent.value.rows.length)
	recent.value = { ...res, rows: [...recent.value.rows, ...res.rows] }
}
async function toggleArchived() {
	showArchived.value = !showArchived.value
	if (showArchived.value && !archived.value) archived.value = await announcementFeed("archived", search.value.trim() || undefined)
}
let t = 0
watch(search, () => {
	window.clearTimeout(t)
	t = window.setTimeout(load, 300)
})
onMounted(load)
const ptr = usePullToRefresh(load)
const empty = computed(() => important.value && recent.value && !important.value.length && !recent.value.rows.length)
</script>

<template>
	<div class="mx-auto max-w-3xl space-y-5">
		<PullIndicator :distance="ptr.distance.value" :refreshing="ptr.refreshing.value" :threshold="ptr.threshold" />
		<header class="flex flex-wrap items-end justify-between gap-3">
			<div>
				<h1 class="page-title">Announcements</h1>
				<p class="mt-1 text-[14px] text-ink-500">News and important updates from the management team.</p>
			</div>
			<div v-if="session.roles.management" class="flex gap-2">
				<RouterLink :to="{ name: 'announcement-manage' }" custom v-slot="{ navigate }">
					<AppButton variant="secondary" @click="navigate"><Settings2 class="h-4 w-4" /> Manage</AppButton>
				</RouterLink>
				<RouterLink :to="{ name: 'announcement-new' }" custom v-slot="{ navigate }">
					<AppButton @click="navigate"><Plus class="h-4 w-4" /> New</AppButton>
				</RouterLink>
			</div>
		</header>

		<div class="relative">
			<Search class="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-400" />
			<input v-model="search" type="search" class="input h-10 py-0 pl-9" placeholder="Search announcements" aria-label="Search announcements" />
		</div>

		<div v-if="error" class="card"><EmptyState :icon="Megaphone" title="Could not load announcements" :body="error"><AppButton size="sm" variant="secondary" @click="load">Try again</AppButton></EmptyState></div>
		<div v-else-if="!important || !recent" class="space-y-2.5"><SkeletonBlock v-for="i in 3" :key="i" class="h-28 rounded-2xl" /></div>
		<div v-else-if="empty && !showArchived" class="card">
			<EmptyState :icon="Megaphone" title="No announcements" body="When management shares news with you, it shows up here." />
		</div>
		<template v-else>
			<section v-if="important.length" aria-labelledby="imp">
				<h2 id="imp" class="section-title mb-2.5">Important</h2>
				<div class="space-y-2.5"><AnnouncementCardItem v-for="a in important" :key="a.name" :a="a" /></div>
			</section>
			<section v-if="recent.rows.length" aria-labelledby="rec">
				<h2 id="rec" class="section-title mb-2.5">Recent</h2>
				<div class="space-y-2.5"><AnnouncementCardItem v-for="a in recent.rows" :key="a.name" :a="a" /></div>
				<div v-if="recent.rows.length < recent.total" class="mt-3 text-center"><AppButton size="sm" variant="secondary" @click="more">Load more</AppButton></div>
			</section>
		</template>

		<section v-if="important && recent">
			<button type="button" class="inline-flex items-center gap-2 text-[13px] font-medium text-ink-600 hover:text-ink-900" :aria-expanded="showArchived" @click="toggleArchived">
				<Archive class="h-4 w-4" /> {{ showArchived ? "Hide archived" : "Show archived announcements" }}
			</button>
			<div v-if="showArchived" class="mt-3 space-y-2.5">
				<SkeletonBlock v-if="!archived" class="h-24 rounded-2xl" />
				<p v-else-if="!archived.rows.length" class="text-[13px] text-ink-500">Nothing archived.</p>
				<template v-else><AnnouncementCardItem v-for="a in archived.rows" :key="a.name" :a="a" class="opacity-80" /></template>
			</div>
		</section>
	</div>
</template>
