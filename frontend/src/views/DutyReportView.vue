<script setup lang="ts">
/** Management: when each person reached their duty place, per day and timing, with a download. */
import { CheckCircle2, ClipboardList, Clock3, Download, MapPin, UserCheck, XCircle } from "lucide-vue-next"
import { computed, onMounted, ref, watch } from "vue"

import type { DutyReport, DutyReportRow } from "@/api/duty"
import { DUTY_LABEL, dutyReport, timeOf } from "@/api/duty"
import AppButton from "@/components/ui/AppButton.vue"
import EmptyState from "@/components/ui/EmptyState.vue"
import SkeletonBlock from "@/components/ui/SkeletonBlock.vue"
import { formatDate } from "@/lib/format"

const iso = (d: Date) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`
const today = iso(new Date())
const from = ref(today)
const to = ref(today)
const data = ref<DutyReport | null>(null)
const error = ref("")
const loading = ref(false)

async function load() {
	loading.value = true
	error.value = ""
	try {
		data.value = await dutyReport(from.value || today, to.value || from.value || today)
	} catch (e) {
		error.value = (e as Error).message
	} finally {
		loading.value = false
	}
}
onMounted(load)
watch([from, to], load)

function preset(days: number) {
	const d = new Date()
	to.value = today
	d.setDate(d.getDate() - (days - 1))
	from.value = iso(d)
}

/** rows grouped by day and timing */
const groups = computed(() => {
	const out: { key: string; date: string; time: string; label: string; rows: DutyReportRow[] }[] = []
	for (const r of data.value?.rows ?? []) {
		const key = `${r.duty_date} ${r.time_label}`
		let g = out[out.length - 1]
		if (!g || g.key !== key) out.push((g = { key, date: r.duty_date, time: r.time_label, label: r.slot_label, rows: [] }))
		g.rows.push(r)
	}
	return out
})
const totals = computed(() => {
	const rows = data.value?.rows ?? []
	const reached = rows.filter((r) => r.status === "reached")
	return {
		duties: rows.length,
		onTime: reached.filter((r) => (r.minutes_late ?? 0) <= 0).length,
		late: reached.filter((r) => (r.minutes_late ?? 0) > 0).length,
		missed: rows.filter((r) => r.status === "missed").length,
	}
})

function lateText(r: DutyReportRow) {
	if (r.minutes_late == null) return ""
	if (r.minutes_late > 0) return `${r.minutes_late} min late`
	if (r.minutes_late < 0) return `${-r.minutes_late} min early`
	return "on time"
}
function placeOf(r: DutyReportRow) {
	return r.duty_type === "Standing" ? r.place : DUTY_LABEL[r.duty_type]
}

function download() {
	const head = ["Date", "Timing", "Starts", "Place", "Staff", "Replacing", "Status", "Reached at", "Early/late (min)", "Marked by manager", "Location given"]
	const lines = (data.value?.rows ?? []).map((r) => [
		r.duty_date,
		r.slot_label,
		r.time_label,
		placeOf(r),
		r.employee_name,
		r.substitute_for_name ?? "",
		r.status === "reached" ? "Reached" : r.status === "missed" ? "Not reached" : "Waiting",
		r.reached_at ? timeOf(r.reached_at) : "",
		r.minutes_late ?? "",
		r.by_manager ? "Yes" : "",
		r.has_location ? "Yes" : "",
	])
	const csv = [head, ...lines].map((row) => row.map((v) => `"${String(v).replace(/"/g, '""')}"`).join(",")).join("\r\n")
	const a = document.createElement("a")
	a.href = URL.createObjectURL(new Blob(["﻿" + csv], { type: "text/csv;charset=utf-8" }))
	a.download = `duty-report-${from.value}${to.value !== from.value ? `-to-${to.value}` : ""}.csv`
	a.click()
	URL.revokeObjectURL(a.href)
}
</script>

<template>
	<div class="mx-auto max-w-4xl space-y-4 pb-10">
		<div>
			<h1 class="page-title">Duty report</h1>
			<p class="mt-0.5 text-[13px] text-ink-500">When each person reached their place. The time is noted when they press "Place reached" (or a manager marks them).</p>
		</div>

		<section class="card flex flex-wrap items-end gap-3 p-4">
			<label><span class="label text-[12px]">From</span><input v-model="from" type="date" class="input" :max="today" /></label>
			<label><span class="label text-[12px]">To</span><input v-model="to" type="date" class="input" :max="today" /></label>
			<div class="flex gap-1.5">
				<AppButton size="sm" variant="secondary" @click="preset(1)">Today</AppButton>
				<AppButton size="sm" variant="secondary" @click="preset(7)">7 days</AppButton>
				<AppButton size="sm" variant="secondary" @click="preset(30)">30 days</AppButton>
			</div>
			<AppButton class="ml-auto" size="sm" :disabled="!data?.rows.length" @click="download"><Download class="h-4 w-4" /> Download</AppButton>
		</section>

		<div v-if="error" class="card"><EmptyState :icon="ClipboardList" title="Could not load the report" :body="error" /></div>
		<template v-else-if="!data || (loading && !data.rows.length)">
			<SkeletonBlock v-for="i in 3" :key="i" class="h-32 rounded-2xl" />
		</template>
		<div v-else-if="!data.rows.length" class="card"><EmptyState :icon="ClipboardList" title="No duties in these days" body="Duty lists made for these days show up here." /></div>

		<template v-else>
			<div class="grid grid-cols-2 gap-2 sm:grid-cols-4">
				<div class="card p-3"><p class="text-[12px] text-ink-500">Duties</p><p class="text-[22px] font-bold tabular-nums text-ink-900">{{ totals.duties }}</p></div>
				<div class="card p-3"><p class="text-[12px] text-emerald-700">On time</p><p class="text-[22px] font-bold tabular-nums text-emerald-700">{{ totals.onTime }}</p></div>
				<div class="card p-3"><p class="text-[12px] text-amber-700">Late</p><p class="text-[22px] font-bold tabular-nums text-amber-700">{{ totals.late }}</p></div>
				<div class="card p-3"><p class="text-[12px] text-red-600">Not reached</p><p class="text-[22px] font-bold tabular-nums text-red-600">{{ totals.missed }}</p></div>
			</div>

			<!-- per person -->
			<section class="card overflow-x-auto p-4">
				<h2 class="section-title mb-2 flex items-center gap-2"><UserCheck class="h-4 w-4 text-ink-400" /> By staff</h2>
				<table class="w-full min-w-[28rem] text-[13px]">
					<thead class="text-left text-[12px] text-ink-500">
						<tr><th class="py-1.5 font-medium">Staff</th><th class="font-medium">Duties</th><th class="font-medium">On time</th><th class="font-medium">Late</th><th class="font-medium">Not reached</th></tr>
					</thead>
					<tbody class="divide-y divide-ink-100">
						<tr v-for="p in data.people" :key="p.employee">
							<td class="py-2 font-medium text-ink-900">{{ p.employee_name }}</td>
							<td class="tabular-nums">{{ p.duties }}</td>
							<td class="tabular-nums text-emerald-700">{{ p.on_time }}</td>
							<td class="tabular-nums" :class="p.late && 'text-amber-700'">{{ p.late }}</td>
							<td class="tabular-nums" :class="p.missed && 'font-semibold text-red-600'">{{ p.missed }}</td>
						</tr>
					</tbody>
				</table>
			</section>

			<!-- per day and timing -->
			<section v-for="g in groups" :key="g.key" class="card divide-y divide-ink-100">
				<h2 class="flex flex-wrap items-center gap-x-2 px-4 pb-2 pt-3.5 text-[14px] font-semibold text-ink-900">
					<Clock3 class="h-4 w-4 text-ink-400" /> {{ formatDate(g.date) }} · {{ g.time }}
					<span class="text-[12.5px] font-normal text-ink-500">{{ g.label }}</span>
				</h2>
				<div v-for="(r, i) in g.rows" :key="i" class="flex items-center gap-3 px-4 py-2.5">
					<CheckCircle2 v-if="r.status === 'reached'" class="h-5 w-5 shrink-0" :class="(r.minutes_late ?? 0) > 0 ? 'text-amber-500' : 'text-emerald-600'" />
					<XCircle v-else-if="r.status === 'missed'" class="h-5 w-5 shrink-0 text-red-500" />
					<Clock3 v-else class="h-5 w-5 shrink-0 text-ink-300" />
					<div class="min-w-0 flex-1">
						<p class="truncate text-[14px] font-medium text-ink-900">{{ r.employee_name }}</p>
						<p class="flex flex-wrap items-center gap-x-2 text-[12.5px] text-ink-500">
							<span class="inline-flex items-center gap-1"><MapPin class="h-3.5 w-3.5" />{{ placeOf(r) }}</span>
							<span v-if="r.substitute_for_name" class="text-amber-700">for {{ r.substitute_for_name }}</span>
							<span v-if="r.by_manager">marked by manager</span>
						</p>
					</div>
					<div class="shrink-0 text-right">
						<template v-if="r.status === 'reached'">
							<p class="text-[14px] font-semibold tabular-nums text-ink-900">{{ timeOf(r.reached_at) }}</p>
							<p class="text-[12px]" :class="(r.minutes_late ?? 0) > 0 ? 'text-amber-700' : 'text-emerald-700'">{{ lateText(r) }}</p>
						</template>
						<p v-else class="text-[12.5px] font-semibold" :class="r.status === 'missed' ? 'text-red-600' : 'text-ink-400'">
							{{ r.status === "missed" ? "Not reached" : "Waiting" }}
						</p>
					</div>
				</div>
			</section>
		</template>
	</div>
</template>
