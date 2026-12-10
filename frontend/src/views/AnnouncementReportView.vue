<script setup lang="ts">
import { CheckCircle2, ClipboardCheck, Eye, EyeOff, Users, XCircle } from "lucide-vue-next"
import { computed, onMounted, reactive, ref, watch } from "vue"
import { useRoute, useRouter } from "vue-router"

import { announcementReport } from "@/api/engagement"
import type { AckRow, AnnouncementStats } from "@/api/engagement"
import StatTile from "@/components/StatTile.vue"
import AppButton from "@/components/ui/AppButton.vue"
import EmptyState from "@/components/ui/EmptyState.vue"
import SkeletonBlock from "@/components/ui/SkeletonBlock.vue"
import { formatDateTime } from "@/lib/format"
import { useSession } from "@/stores/session"

const route = useRoute()
const router = useRouter()
const session = useSession()
const ACK_STATUSES = ["viewed", "acknowledged", "not_viewed", "not_acknowledged"] as const
type AckStatus = (typeof ACK_STATUSES)[number] | ""
const q = (k: string) => (typeof route.query[k] === "string" ? (route.query[k] as string) : "")
const f = reactive({
	announcement: q("announcement"),
	department: "",
	ack_status: (ACK_STATUSES as readonly string[]).includes(q("ack_status")) ? (q("ack_status") as AckStatus) : "",
	employee: "",
})
const rows = ref<AckRow[] | null>(null)
const total = ref(0)
const summary = ref<AnnouncementStats | null>(null)
const options = ref<{ name: string; title: string }[]>([])
const error = ref("")

async function load(more = false) {
	error.value = ""
	if (!more) rows.value = null
	try {
		const res = await announcementReport({
			announcement: f.announcement || undefined,
			department: f.department || undefined,
			ack_status: f.ack_status || undefined,
			employee: f.employee || undefined,
			start: more && rows.value ? rows.value.length : 0,
		})
		rows.value = more && rows.value ? [...rows.value, ...res.rows] : res.rows
		total.value = res.total
		summary.value = res.summary
		options.value = res.announcements
	} catch (e) {
		error.value = (e as Error).message
	}
}
watch(f, () => {
	load()
	// keep the filters in the URL so the view can be shared or reopened
	router.replace({ query: { announcement: f.announcement || undefined, ack_status: f.ack_status || undefined } })
})

/** Clicking a count filters the list to it; clicking it again (or the total) clears it. */
function filterBy(status: AckStatus) {
	f.ack_status = f.ack_status === status ? "" : status
}
onMounted(load)

const tiles = computed(() =>
	summary.value
		? [
				{ label: "Target employees", value: summary.value.target, icon: Users, filter: "" as AckStatus },
				{ label: "Viewed", value: summary.value.viewed, icon: Eye, tone: "bg-sky-50 text-sky-600", filter: "viewed" as AckStatus },
				{ label: "Acknowledged", value: summary.value.acknowledged, icon: CheckCircle2, tone: "bg-emerald-50 text-emerald-600", filter: "acknowledged" as AckStatus },
				{ label: "Not viewed", value: summary.value.not_viewed, icon: EyeOff, tone: "bg-amber-50 text-amber-700", filter: "not_viewed" as AckStatus },
				{ label: "Not acknowledged", value: summary.value.not_acknowledged, icon: XCircle, tone: "bg-red-50 text-red-600", filter: "not_acknowledged" as AckStatus },
				{ label: "Acknowledgement", value: `${summary.value.ack_percent}%`, icon: ClipboardCheck, tone: "bg-ink-100 text-ink-600" },
			]
		: [],
)
</script>

<template>
	<div class="space-y-4">
		<header>
			<h1 class="page-title">Acknowledgement report</h1>
			<p class="mt-1 text-[14px] text-ink-500">Who has opened and confirmed each announcement.</p>
		</header>
		<div class="grid grid-cols-2 gap-2 sm:grid-cols-4">
			<select v-model="f.announcement" class="input col-span-2 h-10 py-0" aria-label="Announcement">
				<option value="">All announcements</option>
				<option v-for="o in options" :key="o.name" :value="o.name">{{ o.title }}</option>
			</select>
			<select v-model="f.department" class="input h-10 py-0" aria-label="Department">
				<option value="">All departments</option>
				<option v-for="d in session.boot?.options?.departments ?? []" :key="d" :value="d">{{ d }}</option>
			</select>
			<select v-model="f.ack_status" class="input h-10 py-0" aria-label="Status">
				<option value="">Any status</option>
				<option value="acknowledged">Acknowledged</option>
				<option value="not_acknowledged">Not acknowledged</option>
				<option value="viewed">Viewed</option>
				<option value="not_viewed">Not viewed</option>
			</select>
		</div>

		<div v-if="error" class="card"><EmptyState :icon="Users" title="Could not load the report" :body="error" /></div>
		<template v-else>
			<div v-if="summary" class="grid grid-cols-2 gap-2 sm:grid-cols-3 lg:grid-cols-6">
				<StatTile
					v-for="t in tiles"
					:key="t.label"
					:label="t.label"
					:value="t.value"
					:icon="t.icon"
					:tone="t.tone"
					:interactive="t.filter !== undefined"
					:active="t.filter !== undefined && f.ack_status === t.filter"
					:hint="t.filter === undefined ? undefined : t.filter === '' ? 'Show everyone' : f.ack_status === t.filter ? 'Tap to clear' : 'Tap to filter'"
					@click="t.filter !== undefined && filterBy(t.filter)"
				/>
			</div>
			<div v-if="!rows" class="space-y-2"><SkeletonBlock v-for="i in 5" :key="i" class="h-12 rounded-xl" /></div>
			<div v-else-if="!rows.length" class="card"><EmptyState :icon="Users" title="No one matches these filters" /></div>
			<div v-else class="card overflow-hidden">
				<table class="w-full text-left text-[13px]">
					<thead class="hidden border-b border-ink-100 bg-ink-50/60 text-xs text-ink-500 sm:table-header-group">
						<tr><th class="px-4 py-2.5 font-medium">Employee</th><th class="px-4 py-2.5 font-medium">Announcement</th><th class="px-4 py-2.5 font-medium">Viewed</th><th class="px-4 py-2.5 font-medium">Acknowledged</th></tr>
					</thead>
					<tbody class="divide-y divide-ink-100">
						<tr v-for="(r, i) in rows" :key="i" class="flex flex-col gap-1 px-4 py-3 sm:table-row sm:p-0">
							<td class="sm:px-4 sm:py-2.5">
								<button type="button" class="font-medium text-ink-900 hover:underline" :title="`Show only ${r.employee_name}`" @click="f.employee = f.employee ? '' : r.employee || ''">{{ r.employee_name }}</button>
								<p class="text-xs text-ink-500">{{ r.department || "—" }}</p>
							</td>
							<td class="truncate text-ink-700 sm:max-w-[16rem] sm:px-4 sm:py-2.5">
								<RouterLink :to="{ name: 'announcement', params: { name: r.announcement } }" class="hover:underline">{{ r.title }}</RouterLink>
							</td>
							<td class="sm:px-4 sm:py-2.5">
								<span v-if="r.viewed_at" class="text-ink-700"><Eye class="mr-1 inline h-3.5 w-3.5 text-sky-600" />{{ formatDateTime(r.viewed_at) }}</span>
								<span v-else class="font-medium text-amber-700">Not viewed</span>
							</td>
							<td class="sm:px-4 sm:py-2.5">
								<span v-if="r.acknowledged_at" class="text-emerald-700"><CheckCircle2 class="mr-1 inline h-3.5 w-3.5" />{{ formatDateTime(r.acknowledged_at) }}</span>
								<span v-else-if="r.require_acknowledgement" class="font-medium text-red-600">Not acknowledged</span>
								<span v-else class="text-ink-400">Not required</span>
							</td>
						</tr>
					</tbody>
				</table>
			</div>
			<div v-if="rows && rows.length < total" class="text-center"><AppButton size="sm" variant="secondary" @click="load(true)">Load more</AppButton></div>
			<p v-if="f.employee" class="text-[13px] text-ink-500">Showing one employee. <button type="button" class="font-medium text-brand-700" @click="f.employee = ''">Show everyone</button></p>
		</template>
	</div>
</template>
