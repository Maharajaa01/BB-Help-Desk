<script setup lang="ts">
/** The signed-in staff member's own duty for one timing, with the "Place reached" button. */
import { Bike, CheckCircle2, ChevronRight, Clock3, Footprints, Loader2, Map as MapIcon, MapPin } from "lucide-vue-next"
import { computed, ref } from "vue"

import type { MyDuty } from "@/api/duty"
import { currentPosition, markReached, timeOf } from "@/api/duty"
import { useToasts } from "@/stores/toast"

/** mapLink: show a link that opens the street map at this duty's timing (the Home page) */
const props = defineProps<{ duty: MyDuty; street?: string; compact?: boolean; mapLink?: boolean }>()
const emit = defineEmits<{ changed: [] }>()
const toasts = useToasts()

const busy = ref(false)
const step = ref("")
const where = computed(() => {
	const d = props.duty
	const with_ = d.partners?.length ? ` with ${d.partners.join(", ")}` : ""
	if (d.duty_type === "Bike Rider") return `Bike round · you ride${with_}`
	if (d.duty_type === "Pillion") return `Bike round · pillion${with_}`
	if (d.duty_type === "Walking") return `Walking round${with_}`
	const base = d.distance_m ? `${d.post_label} · ${d.distance_m} m` : d.post_label
	return d.substitute_for_name ? `${base} (for ${d.substitute_for_name} today)` : base
})

async function reached() {
	busy.value = true
	try {
		step.value = "Getting your location…"
		const pos = await currentPosition()
		step.value = "Confirming…"
		const out = await markReached(props.duty.roster, props.duty.row, pos)
		toasts.success(`${out.place || "Place"} reached at ${timeOf(out.reached_at)}`, "Your time is noted.")
		emit("changed")
	} catch (e) {
		toasts.error("Could not confirm", (e as Error).message)
	} finally {
		busy.value = false
		step.value = ""
	}
}
</script>

<template>
	<div
		class="relative overflow-hidden rounded-2xl p-4 shadow-sm ring-1 sm:p-5"
		:class="duty.reached ? 'bg-emerald-50 ring-emerald-200' : 'bg-gradient-to-br from-amber-50 to-orange-50 ring-amber-200'"
	>
		<div class="flex items-start gap-3">
			<span
				class="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl text-white shadow-sm"
				:class="duty.reached ? 'bg-emerald-600' : 'bg-amber-500'"
			>
				<Bike v-if="duty.duty_type === 'Bike Rider' || duty.duty_type === 'Pillion'" class="h-5 w-5" />
				<Footprints v-else-if="duty.duty_type === 'Walking'" class="h-5 w-5" />
				<MapPin v-else class="h-5 w-5" />
			</span>
			<div class="min-w-0 flex-1">
				<p class="text-[12px] font-semibold uppercase tracking-wide" :class="duty.reached ? 'text-emerald-700' : 'text-amber-800'">
					Your street duty · <span class="whitespace-nowrap">{{ duty.time_label }}<template v-if="duty.end_label"> – {{ duty.end_label }}</template></span>
				</p>
				<p class="mt-0.5 text-[16px] font-bold leading-snug text-ink-900">{{ where }}</p>
				<p v-if="street && !compact" class="text-[13px] text-ink-600">{{ street }}</p>
			</div>
		</div>

		<div class="mt-3.5">
			<p v-if="duty.reached" class="flex items-center gap-2 text-[14px] font-semibold text-emerald-800">
				<CheckCircle2 class="h-5 w-5" /> {{ duty.duty_type === "Standing" ? duty.post_label : "Place" }} reached at {{ timeOf(duty.reached_at) }}
			</p>
			<button
				v-else-if="duty.phase === 'open'"
				type="button"
				class="flex h-12 w-full items-center justify-center gap-2 rounded-xl bg-emerald-600 text-[15px] font-semibold text-white shadow-md shadow-emerald-600/25 transition hover:bg-emerald-700 active:scale-[.98] disabled:opacity-70"
				:disabled="busy"
				@click="reached"
			>
				<Loader2 v-if="busy" class="h-5 w-5 animate-spin" />
				<CheckCircle2 v-else class="h-5 w-5" />
				{{ busy ? step : duty.duty_type === "Standing" ? `${duty.post_label} reached` : "Place reached" }}
			</button>
			<p v-else-if="duty.phase === 'upcoming'" class="flex items-center gap-2 text-[13.5px] text-amber-900">
				<Clock3 class="h-4 w-4" /> You can confirm from {{ timeOf(duty.opens_at) }}. Please be in place before students leave.
			</p>
			<p v-else class="text-[13.5px] font-medium text-red-700">This duty is over and was not confirmed.</p>
		</div>

		<RouterLink
			v-if="mapLink"
			:to="{ name: 'duty', query: { slot: duty.key } }"
			class="mt-3 flex min-h-11 items-center gap-2 rounded-xl bg-white/80 px-3 py-2 text-[13.5px] font-semibold text-ink-800 ring-1 ring-ink-200 transition hover:bg-white active:scale-[.98]"
		>
			<MapIcon class="h-4 w-4 shrink-0 text-brand-700" />
			<span class="min-w-0 flex-1">Your place on the map</span>
			<span class="shrink-0 whitespace-nowrap rounded-full bg-amber-100 px-2 py-0.5 text-[12px] tabular-nums text-amber-900">{{ duty.time_label }}</span>
			<ChevronRight class="h-4 w-4 shrink-0 text-ink-400" />
		</RouterLink>
	</div>
</template>
