<script setup lang="ts">
/**
 * The street drawn like management's map, top to bottom: the street that starts it at the top
 * (a side road joining on the left), the street running down the middle, the main road crossing
 * at the bottom. Buildings (landmarks) sit on their side of the street, and every standing point
 * is a pin on the street edge with the person standing there.
 *
 * Rounds: the bike round (two girls on a scooty) rides the whole road, from the side road at the
 * top to the main road at the bottom and back. Walking: with two walkers one covers the stretch
 * from the street's start to the tuition gate and the other from the gate to the street's end;
 * one walker covers the whole street.
 *
 * Positions come from Duty Settings: each point and landmark has a side (Left/Right) and a place
 * along the street (0 = top, 100 = bottom). Points without a place are spread out evenly.
 */
import { Check, MapPin, UserX } from "lucide-vue-next"
import { computed } from "vue"

import type { DutyLandmark, DutyPhase, DutyPost, DutyRow } from "@/api/duty"
import { timeOf } from "@/api/duty"
import DutyArt from "@/components/duty/DutyArt.vue"
import ScootyGirls from "@/components/duty/ScootyGirls.vue"
import WalkingGirl from "@/components/duty/WalkingGirl.vue"
import PersonPhoto from "@/components/ui/PersonPhoto.vue"

const props = defineProps<{
	place: string
	street: string
	start?: string
	end?: string
	rows: DutyRow[]
	posts: DutyPost[]
	landmarks?: DutyLandmark[]
	phase: DutyPhase
	/** management: points are buttons that open the change sheet */
	editable?: boolean
}>()
const emit = defineEmits<{ select: [row: DutyRow] }>()

const clamp = (n: number) => Math.min(Math.max(n, 4), 96)

const points = computed(() => {
	const rows = props.rows.filter((r) => r.duty_type === "Standing")
	const info = new Map(props.posts.map((p) => [p.post_label, p]))
	const anyPlaced = props.posts.some((p) => (p.position_pct ?? 0) > 0)
	return rows.map((r, i) => {
		const p = info.get(r.post_label)
		const pct = anyPlaced ? (p?.position_pct ?? 0) : ((i + 0.5) / rows.length) * 100
		return { row: r, no: i + 1, side: p?.side === "Left" ? "Left" : "Right", top: clamp(pct), gate: !!p?.is_gate }
	})
})
/** a landmark at either end of the street (0 or 100) stands at the road corner, next to the road */
const CORNER = 97
const marks = computed(() =>
	(props.landmarks ?? []).map((l) => {
		const pct = l.position_pct ?? 0
		const corner = pct >= CORNER ? "bottom" : pct > 0 && pct <= 100 - CORNER ? "top" : null
		return { ...l, side: l.side === "Left" ? "Left" : "Right", top: clamp(pct), corner }
	}),
)
/** sides that have a building at the bottom / top corner: people there stand just clear of it */
const cornerSides = computed(() => ({
	bottom: new Set(marks.value.filter((m) => m.corner === "bottom").map((m) => m.side)),
	top: new Set(marks.value.filter((m) => m.corner === "top").map((m) => m.side)),
}))
function pointTop(p: { side: string; top: number }) {
	if (p.top >= 85 && cornerSides.value.bottom.has(p.side)) return "calc(100% - var(--corner) - 3.4rem)"
	if (p.top <= 15 && cornerSides.value.top.has(p.side)) return "calc(var(--corner) + 3.4rem)"
	return `${p.top}%`
}
const hasTuitionMark = computed(() => marks.value.some((m) => m.kind === "Tuition"))

const bikePair = computed(() => props.rows.filter((r) => r.duty_type === "Bike Rider" || r.duty_type === "Pillion"))
const walkers = computed(() => props.rows.filter((r) => r.duty_type === "Walking"))
// heights of the drawing (rem): side road block, the street, main road block
const TOP = 3
const STREET = 50
const TOTAL = TOP + STREET + 3
/** where the tuition gate is along the street (0-100) */
const gatePct = computed(() => {
	const p = points.value.find((x) => x.gate)
	if (p) return p.top
	const g = props.posts.find((x) => x.is_gate)
	return g && (g.position_pct ?? 0) > 0 ? clamp(g.position_pct!) : 50
})
const gateRem = computed(() => TOP + (STREET * gatePct.value) / 100)

// mover heights incl. the name chip (rem), so they stop inside the drawing
const BIKE_H = 5.2
const WALK_H = 4.4
/** one patrol: from/to = top edge of the mover (rem from the top of the drawing) */
interface Patrol {
	key: string
	kind: "bike" | "walk"
	people: DutyRow[]
	from: number
	to: number
	lane: "center" | "left" | "right"
	seconds: number
	kurta?: string
	dupatta?: string
	label: string
}
const patrols = computed<Patrol[]>(() => {
	const out: Patrol[] = []
	if (bikePair.value.length) {
		// the whole road: from the side road at the top to the main road at the bottom
		const from = 0.2
		const to = TOTAL - BIKE_H - 0.2
		out.push({ key: "bike", kind: "bike", people: bikePair.value, from, to, lane: "center", seconds: 2 * Math.max(10, (to - from) * 0.22), label: "Bike round" })
	}
	const w = walkers.value
	const walkPace = 0.75 // seconds per rem of street
	if (w.length === 1) {
		const from = TOP - 1.5
		const to = TOP + STREET - WALK_H + 1.5
		out.push({ key: w[0]!.row, kind: "walk", people: [w[0]!], from, to, lane: "left", seconds: 2 * (to - from) * walkPace, label: "Walking · whole street" })
	} else if (w.length >= 2) {
		// one from the street's start up to the gate, the other from the gate to the street's end
		const a = { from: TOP - 1.5, to: Math.max(TOP, gateRem.value - WALK_H - 0.4) }
		const b = { from: Math.min(gateRem.value + 0.4, TOP + STREET - WALK_H), to: TOP + STREET - WALK_H + 1.5 }
		out.push({ key: w[0]!.row, kind: "walk", people: [w[0]!], ...a, lane: "left", seconds: 2 * Math.max(6, (a.to - a.from) * walkPace), label: `Walking · ${props.start || "start"} to gate` })
		out.push({ key: w[1]!.row, kind: "walk", people: [w[1]!], ...b, lane: "right", seconds: 2 * Math.max(6, (b.to - b.from) * walkPace), kurta: "#0ea5e9", dupatta: "#facc15", label: `Walking · gate to ${props.end || "end"}` })
	}
	return out
})
function patrolStyle(p: Patrol) {
	return { "--from": `${p.from}rem`, "--to": `${p.to}rem`, animationDuration: `${p.seconds.toFixed(1)}s` }
}

type Tone = "reached" | "waiting" | "late" | "absent" | "vacant"
function tone(r: DutyRow): Tone {
	if (!r.employee) return "vacant"
	if (r.reached) return "reached"
	if (!r.present) return "absent"
	return props.phase === "over" ? "late" : "waiting"
}
const RING: Record<Tone, string> = {
	reached: "ring-emerald-500",
	waiting: "ring-amber-400",
	late: "ring-red-500",
	absent: "ring-red-500",
	vacant: "ring-red-300",
}
const PIN: Record<Tone, string> = {
	reached: "text-emerald-600",
	waiting: "text-amber-500",
	late: "text-red-600",
	absent: "text-red-600",
	vacant: "text-red-400",
}
const PILL: Record<Tone, string> = {
	reached: "bg-emerald-600 text-white",
	waiting: "bg-amber-100 text-amber-900",
	late: "bg-red-600 text-white",
	absent: "bg-red-600 text-white",
	vacant: "bg-red-50 text-red-700 ring-1 ring-inset ring-red-200",
}
function pill(r: DutyRow): string {
	const t = tone(r)
	if (t === "reached") return `✓ ${timeOf(r.reached_at)}`
	if (t === "vacant") return "Nobody"
	if (t === "absent") return "Absent"
	if (t === "late") return "Not reached"
	return props.phase === "open" ? "On the way" : "On duty"
}
function roundTone(people: DutyRow[]) {
	if (people.some((p) => !p.present)) return "bg-red-500 text-white"
	return people.every((p) => p.reached) ? "bg-emerald-500 text-white" : "bg-amber-300 text-amber-950"
}
const firstName = (n: string | null) => (n || "").trim().split(/\s+/)[0] || ""
</script>

<template>
	<div class="card overflow-hidden">
		<div class="scene relative mx-auto max-w-[40rem] select-none" :aria-label="`Map of ${street}`">
			<!-- rounds: over the whole drawing so the bike covers the full road -->
			<div class="lane pointer-events-none absolute inset-y-0 z-20">
				<div
					v-for="(p, i) in patrols"
					:key="p.key"
					class="patrol pointer-events-auto absolute flex flex-col items-center"
					:class="[`lane-${p.lane}`, p.kind === 'bike' ? 'bike' : 'walk']"
					:style="[patrolStyle(p), { animationDelay: `${-i * 3}s` }]"
					:title="`${p.label}: ${p.people.map((x) => x.employee_name).join(' + ')}`"
				>
					<div class="face w-full" :style="{ animationDuration: `${p.seconds.toFixed(1)}s`, animationDelay: `${-i * 3}s` }">
						<div v-if="p.kind === 'bike'" class="art-bike"><ScootyGirls /></div>
						<div v-else class="art-walk"><WalkingGirl :kurta="p.kurta" :dupatta="p.dupatta" /></div>
					</div>
					<span
						class="name mt-px max-w-[6rem] truncate whitespace-nowrap rounded-full px-1.5 py-px text-[9px] font-semibold leading-tight shadow sm:text-[10px]"
						:class="[roundTone(p.people), p.people.some((x) => x.mine) && 'ring-2 ring-brand-500']"
					>
						<Check v-if="p.people.every((x) => x.reached)" class="-mt-px mr-0.5 inline h-2.5 w-2.5" stroke-width="3" />{{ p.people.map((x) => firstName(x.employee_name)).join(" + ") }}
					</span>
				</div>
			</div>
			<!-- the street the map starts from: a side road joining on the left -->
			<div class="relative h-12 bg-lime-50">
				<div class="side-road absolute inset-y-2 left-0 flex items-center overflow-hidden bg-ink-600 pl-2">
					<div class="absolute inset-x-0 top-1/2 border-t-2 border-dashed border-white/60" aria-hidden="true" />
					<span v-if="start" class="relative line-clamp-2 rounded bg-ink-800 px-1.5 py-0.5 text-[10px] font-bold uppercase leading-tight tracking-wide text-white sm:text-[10.5px]">{{ start }}</span>
				</div>
				<div class="road absolute bottom-0 top-2 bg-ink-600" aria-hidden="true" />
			</div>

			<!-- the street itself, with both sides -->
			<div class="relative h-[50rem] bg-lime-50">
				<div class="walk-l absolute inset-y-0 bg-stone-300" aria-hidden="true" />
				<div class="walk-r absolute inset-y-0 bg-stone-300" aria-hidden="true" />
				<div class="road absolute inset-y-0 bg-ink-600">
					<div class="absolute inset-y-0 left-1/2 border-l-2 border-dashed border-white/60" aria-hidden="true" />
					<span class="absolute left-1/2 top-1/2 -translate-x-1/2 -translate-y-1/2 whitespace-nowrap rounded bg-emerald-700 px-1 py-2 text-[10.5px] font-bold uppercase tracking-wider text-white shadow ring-2 ring-white/80 [writing-mode:vertical-rl]">
						{{ street || "Street" }}
					</span>
				</div>

				<!-- buildings: at the outer edge of their side, leaving room for the person by the road -->
				<!-- near either end a building hangs inward, so its name is not hidden under the road there -->
				<div
					v-for="(m, i) in marks.filter((x) => !x.corner)"
					:key="`m${i}`"
					class="absolute flex"
					:class="[
						m.side === 'Left' ? 'zone-l justify-start pl-1' : 'zone-r justify-end pr-1',
						m.top >= 88 ? '-translate-y-full' : m.top <= 12 ? 'translate-y-0' : '-translate-y-1/2',
					]"
					:style="{ top: `${m.top}%` }"
				>
					<div class="building flex flex-col items-center gap-0.5 text-center">
						<DutyArt :kind="m.kind" :label="m.label" class="art w-full drop-shadow-sm" />
						<span
							lang="en" class="label max-w-full rounded px-0.5 py-px text-[9px] font-semibold leading-tight shadow-sm sm:text-[10.5px]"
							:class="m.kind === 'Tuition' ? 'bg-brand-700 text-white' : 'bg-white/90 text-ink-700 ring-1 ring-ink-200'"
						>{{ m.label }}</span>
					</div>
				</div>
				<!-- shops at the road corners: against the footpath, touching the crossing road -->
				<div
					v-for="(m, i) in marks.filter((x) => x.corner)"
					:key="`c${i}`"
					class="corner absolute flex"
					:class="[m.side === 'Left' ? 'corner-l justify-end' : 'corner-r justify-start', m.corner === 'bottom' ? 'bottom-0 items-end' : 'top-0 items-start']"
				>
					<div class="building flex flex-col items-center gap-0.5 text-center" :class="m.corner === 'top' && 'flex-col-reverse'">
						<span
							lang="en" class="label max-w-full rounded px-0.5 py-px text-[9px] font-semibold leading-tight shadow-sm sm:text-[10.5px]"
							:class="m.kind === 'Tuition' ? 'bg-brand-700 text-white' : 'bg-white/90 text-ink-700 ring-1 ring-ink-200'"
						>{{ m.label }}</span>
						<DutyArt :kind="m.kind" :label="m.label" class="art w-full drop-shadow-sm" />
					</div>
				</div>
				<!-- no landmarks set: at least show where the tuition is -->
				<div
					v-for="p in hasTuitionMark ? [] : points.filter((x) => x.gate)"
					:key="`g${p.no}`"
					class="absolute flex -translate-y-1/2"
					:class="p.side === 'Left' ? 'zone-l pl-1' : 'zone-r justify-end pr-1'"
					:style="{ top: `${p.top}%` }"
				>
					<div class="building flex items-center gap-1 rounded-md bg-brand-700 px-1 py-1 text-[9.5px] font-bold leading-tight text-white shadow-sm sm:text-[11px]">
						<DutyArt kind="Tuition" class="h-6 w-7 shrink-0" /> <span class="line-clamp-4">{{ place }}</span>
					</div>
				</div>

				<!-- standing points: a pin on the footpath and the person there -->
				<component
					:is="editable ? 'button' : 'div'"
					v-for="p in points"
					:key="p.row.row"
					:type="editable ? 'button' : undefined"
					class="absolute z-10 flex -translate-y-1/2 items-center"
					:class="[
						p.side === 'Left' ? 'pin-l flex-row-reverse' : 'pin-r',
						editable && 'rounded-xl focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-500',
					]"
					:style="{ top: pointTop(p) }"
					:aria-label="`Point ${p.no}, ${p.row.post_label}: ${p.row.employee_name || 'nobody'}, ${pill(p.row)}`"
					@click="editable && emit('select', p.row)"
				>
					<MapPin class="h-5 w-5 shrink-0 drop-shadow sm:h-6 sm:w-6" :class="PIN[tone(p.row)]" fill="currentColor" stroke="white" />
					<span
						class="card-person relative flex flex-col items-center rounded-xl bg-white/95 px-0.5 pb-1 pt-1.5 text-center shadow-md ring-1 ring-ink-200 transition"
						:class="[editable && 'hover:ring-brand-400', p.row.mine && 'ring-2 ring-brand-500', p.gate && 'bg-brand-50']"
					>
						<span class="absolute -left-1.5 -top-1.5 flex h-5 w-5 items-center justify-center rounded-full bg-ink-800 text-[10.5px] font-bold text-white ring-2 ring-white">{{ p.no }}</span>
						<span v-if="p.row.mine" class="absolute -right-1.5 -top-1.5 rounded-full bg-brand-600 px-1.5 text-[9px] font-bold uppercase text-white ring-2 ring-white">You</span>
						<span class="relative">
							<span v-if="tone(p.row) === 'vacant'" class="flex h-7 w-7 items-center justify-center rounded-lg border-2 border-dashed border-red-300 bg-white text-red-400 sm:h-9 sm:w-9">
								<UserX class="h-4 w-4" />
							</span>
							<PersonPhoto
								v-else
								:name="p.row.employee_name"
								:photo="p.row.photo"
								class="h-7 w-7 text-[10px] ring-2 ring-offset-1 sm:h-9 sm:w-9 sm:text-xs"
								:class="[RING[tone(p.row)], tone(p.row) === 'absent' && 'opacity-60 grayscale', tone(p.row) === 'waiting' && phase === 'open' && 'motion-safe:animate-pulse']"
							/>
							<span v-if="p.row.reached" class="absolute -bottom-1 -right-1 flex h-3.5 w-3.5 items-center justify-center rounded-full bg-emerald-600 text-white ring-2 ring-white">
								<Check class="h-2 w-2" stroke-width="3" />
							</span>
						</span>
						<span class="mt-1 w-full truncate px-0.5 text-[11px] font-semibold text-ink-900 sm:text-[12px]">{{ p.row.employee_name ? firstName(p.row.employee_name) : "Nobody" }}</span>
						<span v-if="p.row.substitute_for_name" class="w-full truncate px-0.5 text-[9px] font-medium text-amber-700">for {{ firstName(p.row.substitute_for_name) }}</span>
						<span class="mt-0.5 max-w-full rounded-full px-1 py-px text-[9px] font-semibold leading-tight sm:px-1.5 sm:text-[10px]" :class="PILL[tone(p.row)]">{{ pill(p.row) }}</span>
					</span>
				</component>
			</div>

			<!-- the main road crossing at the bottom -->
			<div class="relative h-12 bg-lime-50">
				<div class="road absolute top-0 h-2 bg-ink-600" aria-hidden="true" />
				<div class="absolute inset-x-0 bottom-2 top-2 flex items-center justify-center bg-ink-600">
					<div class="absolute inset-x-0 top-1/2 border-t-2 border-dashed border-white/60" aria-hidden="true" />
					<span v-if="end" class="relative rounded bg-ink-800 px-2 py-0.5 text-[10.5px] font-bold uppercase tracking-wide text-white">{{ end }}</span>
				</div>
			</div>
		</div>

		<!-- legend -->
		<div class="flex flex-wrap items-center gap-x-4 gap-y-1 border-t border-ink-100 px-4 py-2.5 text-[11.5px] text-ink-600">
			<span class="inline-flex items-center gap-1.5"><span class="h-2.5 w-2.5 rounded-full bg-emerald-500" /> Reached</span>
			<span class="inline-flex items-center gap-1.5"><span class="h-2.5 w-2.5 rounded-full bg-amber-400" /> On the way</span>
			<span class="inline-flex items-center gap-1.5"><span class="h-2.5 w-2.5 rounded-full bg-red-500" /> Absent / not reached</span>
			<span class="inline-flex items-center gap-1.5"><span class="inline-block h-5 w-7"><ScootyGirls still /></span> Bike round</span>
			<span class="inline-flex items-center gap-1.5"><span class="inline-block h-6 w-3"><WalkingGirl still /></span> Walking round<template v-if="walkers.length > 1"> (start → gate, gate → end)</template></span>
			<span v-if="editable" class="ml-auto text-ink-400">Tap a person to replace or swap</span>
		</div>
	</div>
</template>

<style scoped>
/* phone first: a narrow road leaves each side room for a building and the person by the road */
.scene {
	--road: 2.6rem;
	--walk: 0.4rem;
	/* narrow phones (320–380px): a smaller person card so the buildings keep room for their names */
	--card: clamp(3.3rem, 15vw, 4rem);
	--pin: 1.25rem;
	--bike: 4.6rem;
	/* height of a corner shop (picture + name) */
	--corner: 5.6rem;
}
@media (min-width: 640px) {
	.scene {
		--road: 4.4rem;
		--walk: 0.7rem;
		--card: 5.2rem;
		--pin: 1.5rem;
		--bike: 6rem;
		--corner: 6.6rem;
	}
}
.road {
	left: calc(50% - var(--road) / 2);
	width: var(--road);
}
.side-road {
	right: calc(50% + var(--road) / 2);
}
.walk-l {
	right: calc(50% + var(--road) / 2);
	width: var(--walk);
}
.walk-r {
	left: calc(50% + var(--road) / 2);
	width: var(--walk);
}
.zone-l {
	left: 0;
	right: calc(50% + var(--road) / 2 + var(--walk));
}
.zone-r {
	right: 0;
	left: calc(50% + var(--road) / 2 + var(--walk));
}
/* the person's pin stands on the footpath, the card just outside it */
.pin-l {
	right: calc(50% + var(--road) / 2 - var(--pin) / 2 + var(--walk) / 2);
}
.pin-r {
	left: calc(50% + var(--road) / 2 - var(--pin) / 2 + var(--walk) / 2);
}
/* corner shops stand right against the footpath, facing the street */
.corner-l {
	right: calc(50% + var(--road) / 2 + var(--walk));
	width: 5.5rem;
	height: var(--corner);
}
.corner-r {
	left: calc(50% + var(--road) / 2 + var(--walk));
	width: 5.5rem;
	height: var(--corner);
}
.corner .building {
	width: 100%;
}
.card-person {
	width: var(--card);
}
.building {
	width: max(3rem, calc(100% - var(--card) - var(--pin) - 0.4rem));
	max-width: 7.5rem;
}
.art {
	max-width: 4.5rem;
}
/* names wrap between words; a long word is split with a hyphen rather than cut */
.label {
	hyphens: auto;
	overflow-wrap: break-word;
}
.lane {
	left: calc(50% - var(--road) / 2);
	width: var(--road);
}
/* a patrol goes from --from to --to and back; it turns round at each end */
.patrol {
	top: var(--from);
	animation-name: patrol;
	animation-iteration-count: infinite;
	animation-timing-function: linear;
}
.patrol .face {
	animation-name: face;
	animation-iteration-count: infinite;
	animation-timing-function: steps(1, end);
}
/* the scooty is wider than the narrow phone road: it rides over the footpaths a little */
.bike {
	left: 50%;
	width: var(--bike);
	margin-left: calc(var(--bike) / -2);
}
.art-bike {
	width: 100%;
	aspect-ratio: 120 / 92;
}
.walk {
	width: 2rem;
}
.art-walk {
	width: 100%;
	height: 3.3rem;
}
.lane-left {
	left: -0.2rem;
}
.lane-right {
	right: -0.2rem;
}
.walk .name {
	max-width: 4.5rem;
}
@keyframes patrol {
	0% {
		top: var(--from);
		animation-timing-function: ease-in-out;
	}
	50% {
		top: var(--to);
		animation-timing-function: ease-in-out;
	}
	100% {
		top: var(--from);
	}
}
@keyframes face {
	0% {
		transform: scaleX(1);
	}
	50% {
		transform: scaleX(-1);
	}
	100% {
		transform: scaleX(-1);
	}
}
@media (prefers-reduced-motion: reduce) {
	.patrol,
	.patrol .face {
		animation: none;
	}
}
</style>
