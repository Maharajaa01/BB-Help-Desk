<script setup lang="ts">
import {
	ArrowLeftRight,
	Bike,
	CalendarDays,
	Check,
	ExternalLink,
	ClipboardList,
	Footprints,
	MapPin,
	School,
	Search,
	Settings2,
	ShieldCheck,
	Sparkles,
	UserCheck,
	UserRoundPlus,
	Users,
	UserX,
} from "lucide-vue-next"
import { computed, onBeforeUnmount, onMounted, ref, watch } from "vue"
import { useRoute, useRouter } from "vue-router"

import type { DutyPerson, DutyRounds, DutyRow, DutyView } from "@/api/duty"
import { DUTY_LABEL, dutyPeople, dutyView, planRounds, replaceForDay, setReached, staffTiming, swapDuty, timeOf } from "@/api/duty"
import MyDutyCard from "@/components/duty/MyDutyCard.vue"
import StreetScene from "@/components/duty/StreetScene.vue"
import PullIndicator from "@/components/PullIndicator.vue"
import AppButton from "@/components/ui/AppButton.vue"
import BottomSheet from "@/components/ui/BottomSheet.vue"
import EmptyState from "@/components/ui/EmptyState.vue"
import PersonPhoto from "@/components/ui/PersonPhoto.vue"
import SkeletonBlock from "@/components/ui/SkeletonBlock.vue"
import { usePullToRefresh } from "@/composables/usePullToRefresh"
import { formatDate } from "@/lib/format"
import { useToasts } from "@/stores/toast"

const route = useRoute()
const router = useRouter()
const toasts = useToasts()

const data = ref<DutyView | null>(null)
const error = ref("")
const busy = ref("")

const date = computed(() => (typeof route.query.date === "string" ? route.query.date : ""))
const slotKey = computed(() => (typeof route.query.slot === "string" ? route.query.slot : ""))

async function load() {
	error.value = ""
	try {
		// a notification link opens a specific list: DUTY-2026-12-01-1600
		let d = date.value
		let s = slotKey.value
		const m = typeof route.query.roster === "string" && /^DUTY-(\d{4}-\d{2}-\d{2})-(\d{2})(\d{2})$/.exec(route.query.roster)
		if (m) {
			d = m[1]
			s = `${m[2]}:${m[3]}`
		}
		data.value = await dutyView(d || undefined, s || undefined)
	} catch (e) {
		error.value = (e as Error).message
	}
}
watch([date, slotKey], load)
onMounted(load)
const ptr = usePullToRefresh(load)

// live: arrivals and late check-ins show up for everyone without reloading
let timer = 0
function tick() {
	if (document.visibilityState === "visible" && !busy.value && !pointRow.value && !roundsOpen.value && !staffOpen.value) load()
}
onMounted(() => (timer = window.setInterval(tick, 20_000)))
onBeforeUnmount(() => window.clearInterval(timer))

const isToday = computed(() => !!data.value && data.value.date === data.value.today)
const selected = computed(() => data.value?.slots.find((s) => s.key === data.value?.selected) ?? null)
const roster = computed(() => data.value?.roster ?? null)
const manage = computed(() => !!data.value?.can_manage)
const canEdit = computed(() => manage.value && !!roster.value && roster.value.phase !== "over" && data.value!.date >= data.value!.today)
const standingRows = computed(() => roster.value?.rows.filter((r) => r.duty_type === "Standing") ?? [])
const roundRows = computed(() => roster.value?.rows.filter((r) => r.duty_type !== "Standing") ?? [])
const absentRows = computed(() => standingRows.value.filter((r) => r.employee && !r.present && !r.reached))
const myOpen = computed(() => (data.value?.mine ?? []).filter((d) => d.phase !== "over" || d.reached))
/** management can set rounds on any timing of today or a later day that is not over */
const canPlan = computed(() => manage.value && !!selected.value && selected.value.phase !== "over" && data.value!.date >= data.value!.today)
const subsByMember = computed(() => new Map((data.value?.substitutes ?? []).map((s) => [s.employee, s])))

function pick(key: string) {
	router.replace({ query: { ...route.query, roster: undefined, slot: key } })
}
function setDate(v: string) {
	router.replace({ query: { date: v && v !== data.value?.today ? v : undefined } })
}

async function run(key: string, fn: () => Promise<unknown>, ok?: string) {
	busy.value = key
	try {
		await fn()
		if (ok) toasts.success(ok)
		await load()
		return true
	} catch (e) {
		toasts.error("Could not update the duty", (e as Error).message)
		return false
	} finally {
		busy.value = ""
	}
}

// -------------------------------------------------------------- people (management pickers)
const people = ref<DutyPerson[]>([])
const peopleFor = ref("")
async function loadPeople() {
	const d = data.value?.date ?? ""
	if (peopleFor.value === d && people.value.length) return
	try {
		people.value = await dutyPeople(d || undefined)
		peopleFor.value = d
	} catch (e) {
		toasts.error("Could not load staff", (e as Error).message)
	}
}
const personName = (id: string | null) => people.value.find((p) => p.employee === id)?.employee_name ?? ""

// -------------------------------------------------------------- a standing point: replace / swap
const pointRow = ref<DutyRow | null>(null)
const replacing = ref(false)
const query = ref("")
/** the configured team member behind this point (the absent one when someone is replacing) */
const pointMember = computed(() => {
	const r = pointRow.value
	if (!r) return null
	return r.substitute_for ? { id: r.substitute_for, name: r.substitute_for_name } : { id: r.employee, name: r.employee_name }
})
function openPoint(r: DutyRow) {
	if (!manage.value) return
	pointRow.value = r
	query.value = ""
	replacing.value = false
	if (canEdit.value) loadPeople()
}
const replaceChoices = computed(() => {
	const q = query.value.trim().toLowerCase()
	const busyIds = new Set((roster.value?.rows ?? []).filter((x) => x.employee && x.row !== pointRow.value?.row).map((x) => x.employee))
	// the replacement covers the member in all their timings: not someone standing in any of them
	const memberTimings = new Set(data.value?.team?.find((m) => m.employee === pointMember.value?.id)?.timings ?? [])
	return people.value.filter(
		(p) =>
			!busyIds.has(p.employee) &&
			!(p.timings ?? []).some((k) => memberTimings.has(k)) &&
			(!q || `${p.employee_name} ${p.designation ?? ""}`.toLowerCase().includes(q)),
	)
})
async function replaceWith(p: DutyPerson | null) {
	const m = pointMember.value
	if (!m?.id) return
	const ok = await run(
		"replace",
		() => replaceForDay(m.id!, p?.employee ?? null, data.value?.date),
		p ? `${p.employee_name} replaces ${m.name} for today` : `${m.name} is back on duty`,
	)
	if (ok) pointRow.value = null
}
const swapChoices = computed(() => standingRows.value.filter((r) => r.row !== pointRow.value?.row))
async function swapWith(other: DutyRow) {
	const r = pointRow.value
	if (!r || !roster.value) return
	const ok = await run("swap", () => swapDuty(roster.value!.name, r.row, other.row), `${r.post_label} and ${other.post_label} swapped`)
	if (ok) pointRow.value = null
}

async function toggleReached(r: DutyRow) {
	if (!roster.value) return
	run(r.row, () => setReached(roster.value!.name, r.row, !r.reached))
}

// -------------------------------------------------------------- optional rounds
const roundsOpen = ref(false)
const rounds = ref<DutyRounds>({ bike_rider: null, pillion: null, walkers: [] })
const walker1 = ref<string | null>(null)
const walker2 = ref<string | null>(null)
const bikeOn = ref(false)
const walkOn = ref(false)
/** other timings of the day the same rounds can go to */
const alsoFor = ref<string[]>([])
const otherSlots = computed(() => (data.value?.slots ?? []).filter((s) => s.key !== selected.value?.key && s.phase !== "over"))
/** before the list is made, the timing's team and their replacements for the day are expected to stand */
const standingIds = computed(() => {
	if (roster.value) return new Set(standingRows.value.map((r) => r.employee))
	const team = (data.value?.team ?? []).filter((m) => m.timings.includes(selected.value?.key ?? "")).map((m) => m.employee)
	const subs = (data.value?.substitutes ?? []).filter((s) => team.includes(s.employee)).map((s) => s.substitute)
	return new Set([...team, ...subs])
})
function openRounds() {
	const rows = roundRows.value
	const planned = selected.value?.rounds
	const cur: DutyRounds = roster.value
		? {
				bike_rider: rows.find((r) => r.duty_type === "Bike Rider")?.employee ?? null,
				pillion: rows.find((r) => r.duty_type === "Pillion")?.employee ?? null,
				walkers: rows.filter((r) => r.duty_type === "Walking").map((r) => r.employee!).filter(Boolean),
			}
		: { bike_rider: planned?.bike_rider ?? null, pillion: planned?.pillion ?? null, walkers: planned?.walkers ?? [] }
	alsoFor.value = []
	const last = data.value?.last_rounds
	const standing = standingIds.value
	const fresh = (id: string | null | undefined) => (id && !standing.has(id) ? id : null)
	bikeOn.value = !!cur.bike_rider
	walkOn.value = cur.walkers.length > 0
	// nothing yet: start from the people used last time
	rounds.value = {
		bike_rider: cur.bike_rider ?? fresh(last?.bike_rider),
		pillion: cur.pillion ?? fresh(last?.pillion),
		walkers: cur.walkers,
	}
	const w = cur.walkers.length ? cur.walkers : (last?.walkers ?? []).map(fresh).filter(Boolean) as string[]
	walker1.value = w[0] ?? null
	walker2.value = w[1] ?? null
	roundsOpen.value = true
	loadPeople()
}
const roundChoices = computed(() => people.value.filter((p) => !standingIds.value.has(p.employee)))
const hasRounds = computed(() => (roster.value ? roundRows.value.length > 0 : !!selected.value?.rounds))
function optionsFor(current: string | null, others: (string | null)[]) {
	const taken = new Set(others.filter(Boolean))
	return roundChoices.value.filter((p) => p.employee === current || !taken.has(p.employee))
}
async function saveRounds() {
	if (!selected.value || !data.value) return
	const r: DutyRounds = {
		bike_rider: bikeOn.value ? rounds.value.bike_rider : null,
		pillion: bikeOn.value ? rounds.value.pillion : null,
		walkers: walkOn.value ? [walker1.value, walker2.value].filter((x): x is string => !!x) : [],
	}
	if (bikeOn.value && (!r.bike_rider || !r.pillion)) {
		toasts.error("Pick the rider and the pillion", "Or switch the bike round off.")
		return
	}
	if (walkOn.value && !r.walkers.length) {
		toasts.error("Pick who goes on the walking round", "Or switch the walking round off.")
		return
	}
	const keys = [selected.value.key, ...alsoFor.value]
	const off = !r.bike_rider && !r.walkers.length
	const msg = off ? "Rounds removed" : keys.length > 1 ? `Rounds saved for ${keys.length} timings` : "Rounds saved"
	const ok = await run("rounds", () => planRounds(data.value!.date, keys, r), msg)
	if (ok) roundsOpen.value = false
}

// -------------------------------------------------------------- "Add staff" for one timing: count, places, who stands where
const staffOpen = ref(false)
const staffCount = ref(0)
/** chosen place -> employee */
const staffPlaces = ref<string[]>([])
const staffWho = ref<Record<string, string>>({})
const activePoints = computed(() => data.value?.posts ?? [])
const maxStanding = computed(() => Math.min(data.value?.max_standing ?? 5, activePoints.value.length))
const staffChoose = computed(() => staffCount.value < activePoints.value.length)
/** chosen places in street order */
const staffRows = computed(() => {
	const chosen = staffChoose.value ? new Set(staffPlaces.value) : null
	return activePoints.value.filter((p) => !chosen || chosen.has(p.post_label))
})
function openStaff() {
	const current = roster.value
		? standingRows.value.map((r) => ({ post_label: r.post_label, employee: r.substitute_for || r.employee }))
		: (selected.value?.positions ?? [])
	const pts = current.length ? current.map((x) => x.post_label) : (selected.value?.default_points ?? [])
	staffCount.value = Math.min(pts.length || maxStanding.value, maxStanding.value)
	staffPlaces.value = pts.slice(0, staffCount.value)
	staffWho.value = Object.fromEntries(current.filter((x) => x.employee).map((x) => [x.post_label, x.employee!]))
	staffOpen.value = true
	loadPeople()
}
function setStaffCount(n: number) {
	staffCount.value = n
	staffPlaces.value = staffPlaces.value.slice(0, n)
}
function toggleStaffPlace(label: string) {
	const i = staffPlaces.value.indexOf(label)
	if (i >= 0) staffPlaces.value.splice(i, 1)
	else if (staffPlaces.value.length < staffCount.value) staffPlaces.value.push(label)
}
/** people for one place: not already chosen for another place */
function whoOptions(label: string) {
	const taken = new Set(Object.entries(staffWho.value).filter(([k, v]) => k !== label && v && staffRows.value.some((r) => r.post_label === k)).map(([, v]) => v))
	return people.value.filter((p) => !taken.has(p.employee))
}
async function saveStaff() {
	if (!selected.value) return
	if (staffChoose.value && staffPlaces.value.length !== staffCount.value) {
		toasts.error(`Choose ${staffCount.value} place${staffCount.value > 1 ? "s" : ""}`, "One place for each staff member.")
		return
	}
	const places = staffRows.value.map((p) => ({ post_label: p.post_label, employee: staffWho.value[p.post_label] ?? "" }))
	const missing = places.find((p) => !p.employee)
	if (missing) {
		toasts.error(`Choose who stands at ${missing.post_label}`)
		return
	}
	const key = selected.value.key
	busy.value = "staff"
	try {
		const out = await staffTiming(key, places)
		toasts.success(out.allocated ? `Duty list for ${selected.value.time_label} made` : "Staff saved", out.note)
		staffOpen.value = false
		await load()
	} catch (e) {
		toasts.error("Could not save the staff", (e as Error).message)
	} finally {
		busy.value = ""
	}
}
/** staff can be set for any timing of today or later; a timing already over today is saved for tomorrow */
const canStaff = computed(() => manage.value && !!selected.value && data.value!.date >= data.value!.today)
const staffForTomorrow = computed(() => isToday.value && selected.value?.phase === "over")

function roundIcons(s: { rounds?: DutyRounds | null }) {
	return { bike: !!s.rounds?.bike_rider, walk: !!s.rounds?.walkers.length }
}
function where(r: DutyRow) {
	if (r.duty_type !== "Standing") return DUTY_LABEL[r.duty_type]
	return r.distance_m ? `${r.post_label} · ${r.distance_m} m` : r.post_label
}
function pointNo(r: DutyRow) {
	return standingRows.value.findIndex((x) => x.row === r.row) + 1
}
function mapUrl(r: DutyRow) {
	return r.location ? `https://www.google.com/maps?q=${r.location.lat},${r.location.lng}` : ""
}
</script>

<template>
	<div class="space-y-4">
		<PullIndicator :distance="ptr.distance.value" :refreshing="ptr.refreshing.value" :threshold="ptr.threshold" />

		<div class="flex flex-wrap items-end justify-between gap-3">
			<div class="min-w-0">
				<h1 class="page-title flex items-center gap-2"><ShieldCheck class="h-6 w-6 text-emerald-600" /> Street duty</h1>
				<p class="mt-0.5 text-[13px] text-ink-500">
					<template v-if="data">{{ data.place_name }}<template v-if="data.street_name"> · {{ data.street_name }}</template> · </template>
					Students leave safely and quietly
				</p>
			</div>
			<div v-if="manage" class="flex items-center gap-2">
				<label class="relative">
					<CalendarDays class="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-400" />
					<input
						type="date"
						class="input h-10 w-[11rem] py-0 pl-9"
						:value="data?.date"
						aria-label="Duty date"
						@change="setDate(($event.target as HTMLInputElement).value)"
					/>
				</label>
				<RouterLink :to="{ name: 'duty-report' }" class="inline-flex h-10 items-center gap-2 rounded-xl border border-ink-200 bg-white px-3 text-[14px] font-medium text-ink-800 shadow-sm hover:bg-ink-50">
					<ClipboardList class="h-4 w-4" /> <span class="hidden sm:inline">Report</span>
				</RouterLink>
			</div>
		</div>

		<div v-if="error" class="card">
			<EmptyState :icon="ShieldCheck" title="Could not load the duty list" :body="error">
				<AppButton variant="secondary" size="sm" @click="load">Try again</AppButton>
			</EmptyState>
		</div>
		<template v-else-if="!data">
			<SkeletonBlock class="h-36 rounded-2xl" />
			<SkeletonBlock class="h-12 rounded-xl" />
			<SkeletonBlock class="h-72 rounded-2xl" />
		</template>

		<template v-else>
			<p v-if="!data.enabled" class="rounded-xl bg-amber-50 px-4 py-3 text-[13px] text-amber-900 ring-1 ring-amber-200">
				Automatic allocation is switched off in duty settings.
			</p>
			<p v-if="!isToday" class="rounded-xl bg-ink-100 px-4 py-2.5 text-[13px] text-ink-700">
				Showing {{ formatDate(data.date) }}.
				<button type="button" class="font-semibold text-brand-700 hover:underline" @click="setDate('')">Back to today</button>
			</p>

			<!-- my own duties today -->
			<div v-if="myOpen.length" class="grid gap-3 sm:grid-cols-2">
				<MyDutyCard v-for="d in myOpen" :key="d.row" :duty="d" :street="data.street_name" @changed="load" />
			</div>

			<!-- my rounds planned ahead -->
			<section v-if="data.planned?.length" class="card p-4">
				<h2 class="section-title mb-2 flex items-center gap-2"><Bike class="h-4 w-4 text-ink-400" /> Your planned rounds</h2>
				<ul class="space-y-2">
					<li v-for="(p, i) in data.planned" :key="i" class="flex items-center gap-3 rounded-xl bg-ink-50 px-3 py-2.5">
						<Bike v-if="p.duty_type !== 'Walking'" class="h-5 w-5 shrink-0 text-brand-600" />
						<Footprints v-else class="h-5 w-5 shrink-0 text-brand-600" />
						<span class="min-w-0 flex-1 text-[13.5px]">
							<span class="block font-semibold text-ink-900">{{ p.duty_date === data.today ? "Today" : formatDate(p.duty_date) }} · {{ p.time_label }}</span>
							<span class="block truncate text-ink-600">{{ DUTY_LABEL[p.duty_type] }}<template v-if="p.partners.length"> · with {{ p.partners.join(", ") }}</template></span>
						</span>
					</li>
				</ul>
			</section>

			<!-- timings -->
			<div v-if="data.slots.length" class="-mx-1 flex gap-2 overflow-x-auto px-1 pb-1" role="tablist" aria-label="Duty timings">
				<button
					v-for="s in data.slots"
					:key="s.key"
					type="button"
					role="tab"
					:aria-selected="s.key === data.selected"
					class="relative min-w-[9.5rem] shrink-0 rounded-2xl border px-3.5 py-2.5 text-left transition"
					:class="s.key === data.selected ? 'border-brand-600 bg-brand-600 text-white shadow-md shadow-brand-600/25' : 'border-ink-200 bg-white text-ink-800 hover:border-ink-300'"
					@click="pick(s.key)"
				>
					<span v-if="s.mine" class="absolute right-2.5 top-2.5 h-2 w-2 rounded-full bg-amber-400 ring-2 ring-white" title="You are on duty" />
					<span class="block text-[15px] font-bold tabular-nums">{{ s.time_label }} – {{ s.end_label }}</span>
					<span class="block max-w-[11rem] truncate text-[12px]" :class="s.key === data.selected ? 'text-white/80' : 'text-ink-500'">{{ s.slot_label }}</span>
					<span v-if="roundIcons(s).bike || roundIcons(s).walk" class="absolute right-2.5 bottom-2.5 flex gap-1" :class="s.key === data.selected ? 'text-white/90' : 'text-brand-600'" title="Rounds set">
						<Bike v-if="roundIcons(s).bike" class="h-3.5 w-3.5" /><Footprints v-if="roundIcons(s).walk" class="h-3.5 w-3.5" />
					</span>
					<span class="mt-1 block text-[11.5px] font-semibold" :class="s.key === data.selected ? 'text-white' : s.counts?.absent_standing ? 'text-red-600' : s.phase === 'open' ? 'text-emerald-700' : 'text-ink-500'">
						<template v-if="s.counts">{{ s.counts.reached }}/{{ s.counts.filled }} reached<template v-if="s.counts.absent_standing"> · {{ s.counts.absent_standing }} absent</template></template>
						<template v-else-if="s.phase === 'over'">Not allocated</template>
						<template v-else>Allocates {{ timeOf(s.allocate_at) }}</template>
					</span>
				</button>
			</div>
			<div v-else class="card">
				<EmptyState :icon="CalendarDays" title="No duty timings yet" :body="manage ? 'Add the duty timings in duty settings.' : 'Your managers have not set up the duty timings yet.'">
					<RouterLink v-if="manage" :to="{ name: 'duty-settings' }"><AppButton size="sm"><Settings2 class="h-4 w-4" /> Duty settings</AppButton></RouterLink>
				</EmptyState>
			</div>

			<!-- selected timing -->
			<template v-if="selected && roster">
				<!-- absent team members -->
				<div v-if="absentRows.length" class="rounded-2xl bg-red-50 p-3.5 ring-1 ring-red-200">
					<p class="flex items-center gap-2 text-[14px] font-semibold text-red-800">
						<UserX class="h-4 w-4" /> {{ absentRows.length === 1 ? "Duty staff absent" : `${absentRows.length} duty staff absent` }}
					</p>
					<div class="mt-2 flex flex-wrap gap-2">
						<component
							:is="canEdit ? 'button' : 'span'"
							v-for="r in absentRows"
							:key="r.row"
							:type="canEdit ? 'button' : undefined"
							class="inline-flex items-center gap-2 rounded-xl bg-white px-2.5 py-1.5 text-[13px] text-ink-800 shadow-sm ring-1 ring-red-200"
							:class="canEdit && 'hover:bg-red-100'"
							@click="canEdit && openPoint(r)"
						>
							<span class="font-semibold">{{ r.employee_name }}</span>
							<span class="text-ink-500">· Point {{ pointNo(r) }}</span>
							<span v-if="r.substitute_for_name" class="text-[12px] text-amber-700">(replacing {{ r.substitute_for_name }})</span>
							<span v-if="canEdit" class="font-semibold text-brand-700">Replace</span>
						</component>
					</div>
					<p class="mt-2 text-[12px] text-red-700/80">No attendance marked today. If they check in late, this goes away by itself.</p>
				</div>

				<div class="flex flex-wrap items-center gap-2">
					<div class="flex flex-wrap gap-2 text-[13px]">
						<span class="inline-flex items-center gap-1.5 rounded-full bg-emerald-50 px-3 py-1 font-semibold text-emerald-800 ring-1 ring-inset ring-emerald-200">
							<Check class="h-3.5 w-3.5" /> {{ roster.counts.reached }} of {{ roster.counts.filled }} in place
						</span>
						<span class="inline-flex items-center gap-1.5 rounded-full bg-ink-100 px-3 py-1 text-ink-700">
							{{ roster.time_label }} – {{ roster.end_label }} · {{ roster.slot_label }}
						</span>
					</div>
					<div v-if="canEdit" class="ml-auto flex gap-2">
						<AppButton size="sm" variant="secondary" @click="openRounds">
							<Bike class="h-4 w-4" /> {{ roundRows.length ? "Edit rounds" : "Add rounds" }}
						</AppButton>
						<AppButton size="sm" variant="secondary" :loading="busy === 'staff'" @click="openStaff">
							<UserRoundPlus class="h-4 w-4" /> Change staff
						</AppButton>
					</div>
				</div>

				<StreetScene
					:place="data.place_name"
					:street="data.street_name"
					:start="data.street_start"
					:end="data.street_end"
					:rows="roster.rows"
					:posts="data.posts"
					:landmarks="data.landmarks"
					:phase="roster.phase"
					:editable="manage"
					@select="openPoint"
				/>

				<!-- list -->
				<section class="card divide-y divide-ink-100">
					<h2 class="section-title px-4 pb-2 pt-3.5">Who is where</h2>
					<div v-for="r in [...standingRows, ...roundRows]" :key="r.row" class="flex items-center gap-3 px-4 py-3" :class="r.mine && 'bg-brand-50/60'">
						<div class="relative shrink-0">
							<PersonPhoto v-if="r.employee" :name="r.employee_name" :photo="r.photo" class="h-11 w-11 text-sm" :class="!r.present && !r.reached && 'opacity-60 grayscale'" />
							<span v-else class="flex h-11 w-11 items-center justify-center rounded-2xl border-2 border-dashed border-red-300 text-red-400"><UserX class="h-5 w-5" /></span>
							<span v-if="r.duty_type === 'Standing'" class="absolute -left-1.5 -top-1.5 flex h-5 w-5 items-center justify-center rounded-full bg-ink-800 text-[10.5px] font-bold text-white ring-2 ring-white">{{ pointNo(r) }}</span>
						</div>
						<div class="min-w-0 flex-1">
							<p class="truncate text-[14px] font-semibold text-ink-900">
								{{ r.employee_name || "Nobody" }}<span v-if="r.mine" class="ml-1.5 text-[12px] font-medium text-brand-700">(you)</span>
							</p>
							<p class="flex flex-wrap items-center gap-x-2 text-[12.5px] text-ink-500">
								<span class="inline-flex items-center gap-1">
									<Bike v-if="r.duty_type === 'Bike Rider' || r.duty_type === 'Pillion'" class="h-3.5 w-3.5" />
									<Footprints v-else-if="r.duty_type === 'Walking'" class="h-3.5 w-3.5" />
									<MapPin v-else class="h-3.5 w-3.5" />{{ where(r) }}
								</span>
								<span v-if="r.substitute_for_name" class="text-amber-700">for {{ r.substitute_for_name }} (today only)</span>
								<span v-if="r.employee && !r.present" class="font-semibold text-red-600">Absent</span>
								<span v-if="manage && r.manual && !r.substitute_for_name" class="text-ink-400">changed by hand</span>
							</p>
						</div>
						<div class="flex shrink-0 items-center gap-1.5">
							<a v-if="manage && r.location" :href="mapUrl(r)" target="_blank" rel="noopener" class="rounded-lg p-2 text-ink-400 hover:bg-ink-100 hover:text-ink-700" title="Where they confirmed from">
								<ExternalLink class="h-4 w-4" />
							</a>
							<span v-if="r.reached" class="rounded-full bg-emerald-600 px-2.5 py-1 text-[11.5px] font-semibold text-white">{{ timeOf(r.reached_at) }}</span>
							<span v-else-if="r.employee && r.present" class="rounded-full px-2.5 py-1 text-[11.5px] font-semibold" :class="roster.phase === 'over' ? 'bg-red-50 text-red-700' : 'bg-amber-100 text-amber-900'">
								{{ roster.phase === "over" ? "Not reached" : "Waiting" }}
							</span>
							<template v-if="manage">
								<AppButton v-if="r.employee" size="sm" variant="ghost" :loading="busy === r.row" :title="r.reached ? 'Undo reached' : 'Mark as reached'" @click="toggleReached(r)">
									{{ r.reached ? "Undo" : "Mark" }}
								</AppButton>
								<AppButton v-if="canEdit && r.duty_type === 'Standing'" size="sm" variant="secondary" @click="openPoint(r)">Change</AppButton>
								<AppButton v-else-if="canEdit" size="sm" variant="secondary" @click="openRounds">Change</AppButton>
							</template>
						</div>
					</div>
					<div v-if="!roundRows.length" class="flex items-center gap-3 px-4 py-3 text-[13px] text-ink-500">
						<span class="flex h-11 w-11 shrink-0 items-center justify-center rounded-2xl bg-ink-50 text-ink-400"><Bike class="h-5 w-5" /></span>
						<span class="flex-1">No bike or walking round this timing.</span>
						<AppButton v-if="canEdit" size="sm" variant="secondary" @click="openRounds">Add</AppButton>
					</div>
				</section>
			</template>

			<div v-else-if="selected" class="card">
				<EmptyState
					:icon="Users"
					:title="
						selected.phase === 'over'
							? isToday
								? `The ${selected.time_label} timing is over for today`
								: 'No duty list for this timing'
							: manage && selected.team_size === 0
								? 'No staff in this timing yet'
								: `Duty list is made at ${timeOf(selected.allocate_at)}`
					"
					:body="
						selected.phase === 'over'
							? isToday
								? manage
									? 'You can still set its staff now: tap Add staff. The list is made tomorrow before it starts.'
									: 'No list was made for it today. The next one is made tomorrow before it starts.'
								: ''
							: manage && selected.team_size === 0
								? 'Tap Add staff: choose how many, the places and who stands at each. The list is made right away.'
								: 'This timing\'s standing team is placed automatically, moving one point each day (the gate person stays at the gate). Absent staff are shown from today\'s attendance.'
					"
				>
					<AppButton v-if="canStaff" size="sm" :loading="busy === 'staff'" @click="openStaff">
						<UserRoundPlus class="h-4 w-4" />
						{{ staffForTomorrow ? (selected.team_size ? "Change staff for tomorrow" : "Add staff for tomorrow") : selected.team_size ? "Change staff & allocate" : "Add staff" }}
					</AppButton>
				</EmptyState>
				<!-- rounds are only on when needed: plan them before the list is made -->
				<div v-if="canPlan" class="mx-4 mb-4 flex flex-wrap items-center gap-3 rounded-xl bg-ink-50 px-3.5 py-3 ring-1 ring-ink-200">
					<span class="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-white text-brand-600 ring-1 ring-ink-200"><Bike class="h-5 w-5" /></span>
					<span class="min-w-0 flex-1 text-[13px]">
						<template v-if="selected.rounds">
							<span class="block font-semibold text-ink-900">Rounds planned</span>
							<span class="block text-ink-600">
								<template v-if="selected.rounds.bike_rider">Bike: {{ selected.rounds.names.slice(0, 2).join(" + ") }}</template>
								<template v-if="selected.rounds.bike_rider && selected.rounds.walkers.length"> · </template>
								<template v-if="selected.rounds.walkers.length">Walking: {{ selected.rounds.names.slice(selected.rounds.bike_rider ? 2 : 0).join(", ") }}</template>
							</span>
						</template>
						<template v-else>
							<span class="block font-semibold text-ink-900">No bike or walking round</span>
							<span class="block text-ink-500">Only when needed. They are added to the list when it is made.</span>
						</template>
					</span>
					<AppButton size="sm" variant="secondary" @click="openRounds">{{ selected.rounds ? "Change" : "Add rounds" }}</AppButton>
				</div>
			</div>

			<!-- management: today's standing team -->
			<section v-if="manage && data.team?.length" class="card p-4">
				<h2 class="section-title mb-2 flex items-center gap-2"><Users class="h-4 w-4 text-ink-400" /> Standing teams · {{ isToday ? "today" : formatDate(data.date) }}</h2>
				<ul class="grid gap-2 sm:grid-cols-2">
					<li v-for="m in data.team" :key="m.employee" class="flex items-center gap-2.5 rounded-xl bg-ink-50 px-2.5 py-2">
						<PersonPhoto :name="m.employee_name" :photo="m.photo" class="h-9 w-9 text-xs" :class="!m.present && 'opacity-60 grayscale'" />
						<span class="min-w-0 flex-1">
							<span class="block truncate text-[13.5px] font-medium text-ink-900">{{ m.employee_name }}</span>
							<span class="block truncate text-[12px] text-ink-500">{{ m.timing_labels.join(", ") }}</span>
							<span v-if="subsByMember.get(m.employee)" class="block truncate text-[12px] text-amber-700">Replaced by {{ subsByMember.get(m.employee)!.substitute_name }}</span>
						</span>
						<span class="shrink-0 rounded-full px-2 py-0.5 text-[11px] font-semibold" :class="m.present ? 'bg-emerald-50 text-emerald-700' : 'bg-red-50 text-red-600'">
							{{ m.present ? "Present" : "Absent" }}
						</span>
					</li>
				</ul>
				<p class="mt-2 text-[12px] text-ink-500">A replacement covers that person in all their timings, for the day only. Tomorrow the configured teams are back.</p>
			</section>
		</template>

		<!-- "Add staff" for one timing: how many, which places, who stands where -->
		<BottomSheet :open="staffOpen" :title="selected ? `Staff · ${selected.time_label} · ${selected.slot_label}` : ''" @close="staffOpen = false">
			<p v-if="staffForTomorrow" class="mb-3 rounded-lg bg-amber-50 px-3 py-2 text-[12.5px] text-amber-900">This timing is over for today. What you choose is used from tomorrow.</p>
			<p class="mb-2 text-[13.5px] font-semibold text-ink-800">1. How many staff? <span class="font-normal text-ink-500">(at most {{ maxStanding }})</span></p>
			<div class="flex flex-wrap gap-2">
				<button
					v-for="n in maxStanding"
					:key="n"
					type="button"
					class="h-11 min-w-11 rounded-xl px-3 text-[16px] font-bold tabular-nums ring-1 transition"
					:class="staffCount === n ? 'bg-brand-600 text-white ring-brand-600' : 'bg-white text-ink-700 ring-ink-200 hover:bg-ink-50'"
					@click="setStaffCount(n)"
				>
					{{ n }}
				</button>
			</div>
			<template v-if="staffChoose && staffCount">
				<p class="mb-2 mt-4 text-[13.5px] font-semibold text-ink-800">
					2. Choose {{ staffCount }} place{{ staffCount > 1 ? "s" : "" }}
					<span class="font-normal" :class="staffPlaces.length === staffCount ? 'text-emerald-700' : 'text-amber-700'">({{ staffPlaces.length }} of {{ staffCount }})</span>
				</p>
				<div class="grid gap-2 sm:grid-cols-2">
					<button
						v-for="p in activePoints"
						:key="p.post_label"
						type="button"
						class="flex min-h-11 items-center gap-2 rounded-xl px-3 py-2 text-left text-[14px] font-medium ring-1 transition disabled:opacity-40"
						:class="staffPlaces.includes(p.post_label) ? 'bg-brand-600 text-white ring-brand-600' : 'bg-white text-ink-800 ring-ink-200 hover:bg-ink-50'"
						:disabled="!staffPlaces.includes(p.post_label) && staffPlaces.length >= staffCount"
						@click="toggleStaffPlace(p.post_label)"
					>
						<School v-if="p.is_gate" class="h-4 w-4 shrink-0" /><MapPin v-else class="h-4 w-4 shrink-0" /> {{ p.post_label }}
						<Check v-if="staffPlaces.includes(p.post_label)" class="ml-auto h-4 w-4" />
					</button>
				</div>
			</template>
			<template v-if="staffRows.length && (!staffChoose || staffPlaces.length === staffCount)">
				<p class="mb-2 mt-4 text-[13.5px] font-semibold text-ink-800">{{ staffChoose ? 3 : 2 }}. Who stands where?</p>
				<div class="space-y-2">
					<label v-for="p in staffRows" :key="p.post_label" class="flex items-center gap-2 rounded-xl bg-ink-50 px-3 py-2">
						<span class="flex w-36 shrink-0 items-center gap-1.5 text-[13.5px] font-semibold text-ink-900">
							<School v-if="p.is_gate" class="h-4 w-4 text-amber-600" /><MapPin v-else class="h-4 w-4 text-ink-400" />
							<span class="truncate">{{ p.post_label }}</span>
						</span>
						<select v-model="staffWho[p.post_label]" class="input min-w-0 flex-1">
							<option :value="undefined" disabled>Choose staff</option>
							<option v-for="o in whoOptions(p.post_label)" :key="o.employee" :value="o.employee">
								{{ o.employee_name }}{{ o.present ? "" : " (absent today)" }}
							</option>
						</select>
					</label>
				</div>
				<p class="mt-2 text-[12.5px] text-ink-500">
					<template v-if="staffRows.some((p) => p.is_gate)">The person at the tuition gate stays there every day. </template>
					From tomorrow the others move on by one place each day.
				</p>
			</template>
			<AppButton class="mt-4" block :loading="busy === 'staff'" @click="saveStaff">
				<Sparkles class="h-4 w-4" /> {{ isToday && !staffForTomorrow ? "Allocate" : "Save for tomorrow" }}
			</AppButton>
		</BottomSheet>

		<!-- a standing point: replace for today / swap -->
		<BottomSheet :open="!!pointRow" :title="pointRow ? `Point ${pointNo(pointRow)} · ${pointRow.post_label} · ${roster?.time_label}` : ''" @close="pointRow = null">
			<template v-if="pointRow && pointMember">
				<div class="mb-3 flex items-center gap-3 rounded-xl bg-ink-50 p-2.5">
					<PersonPhoto :name="pointRow.employee_name" :photo="pointRow.photo" class="h-11 w-11 text-sm" :class="!pointRow.present && 'opacity-60 grayscale'" />
					<div class="min-w-0 flex-1">
						<p class="truncate text-[14px] font-semibold text-ink-900">{{ pointRow.employee_name || "Nobody" }}</p>
						<p class="text-[12.5px]" :class="pointRow.present ? 'text-emerald-700' : 'text-red-600'">
							{{ pointRow.present ? "Present today" : "Absent today (no attendance)" }}
							<span v-if="pointRow.substitute_for_name" class="text-amber-700"> · replacing {{ pointRow.substitute_for_name }}</span>
						</p>
					</div>
				</div>

				<p v-if="!canEdit" class="text-[13px] text-ink-500">This timing is over and can no longer be changed.</p>

				<template v-else-if="!replacing">
					<div class="space-y-2">
						<button
							type="button"
							class="flex w-full items-center gap-3 rounded-xl px-3 py-2.5 text-left ring-1 transition"
							:class="pointRow.present ? 'ring-ink-200 hover:bg-ink-50' : 'bg-red-50 ring-red-200 hover:bg-red-100'"
							@click="replacing = true"
						>
							<UserRoundPlus class="h-5 w-5 shrink-0 text-brand-700" />
							<span class="min-w-0 flex-1">
								<span class="block text-[14px] font-semibold text-ink-900">
									{{ pointRow.substitute_for ? "Change the replacement" : `Replace ${pointMember.name} for today` }}
								</span>
								<span class="block text-[12px] text-ink-500">All of today's remaining timings. Tomorrow {{ pointMember.name }} is back.</span>
							</span>
						</button>
						<button
							v-if="pointRow.substitute_for"
							type="button"
							class="flex w-full items-center gap-3 rounded-xl px-3 py-2.5 text-left ring-1 ring-ink-200 transition hover:bg-ink-50"
							:disabled="busy === 'replace'"
							@click="replaceWith(null)"
						>
							<UserCheck class="h-5 w-5 shrink-0 text-emerald-600" />
							<span class="block text-[14px] font-semibold text-ink-900">Bring {{ pointMember.name }} back</span>
						</button>
					</div>

					<h3 class="mb-1.5 mt-4 flex items-center gap-1.5 text-[12.5px] font-semibold uppercase tracking-wide text-ink-500"><ArrowLeftRight class="h-3.5 w-3.5" /> Swap point with (this timing)</h3>
					<ul class="-mx-2 max-h-[35vh] space-y-1 overflow-y-auto px-2">
						<li v-for="o in swapChoices" :key="o.row">
							<button type="button" class="flex w-full items-center gap-3 rounded-xl px-2 py-1.5 text-left hover:bg-ink-50" :disabled="busy === 'swap'" @click="swapWith(o)">
								<PersonPhoto :name="o.employee_name" :photo="o.photo" class="h-9 w-9 text-xs" />
								<span class="min-w-0 flex-1">
									<span class="block truncate text-[13.5px] font-medium text-ink-900">{{ o.employee_name || "Nobody" }}</span>
									<span class="block truncate text-[12px] text-ink-500">Point {{ pointNo(o) }} · {{ o.post_label }}</span>
								</span>
								<ArrowLeftRight class="h-4 w-4 text-ink-400" />
							</button>
						</li>
					</ul>
				</template>

				<template v-else>
					<p class="mb-2 text-[13px] text-ink-500">Who stands in for {{ pointMember.name }} today? Present staff are listed first.</p>
					<label class="relative mb-2 block">
						<Search class="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-400" />
						<input v-model="query" type="search" class="input pl-9" placeholder="Search staff" />
					</label>
					<ul class="-mx-2 max-h-[45vh] space-y-1 overflow-y-auto px-2">
						<li v-for="p in replaceChoices" :key="p.employee">
							<button
								type="button"
								class="flex w-full items-center gap-3 rounded-xl px-2 py-2 text-left transition hover:bg-ink-50"
								:class="pointRow.employee === p.employee && 'bg-brand-50 ring-1 ring-brand-200'"
								:disabled="busy === 'replace'"
								@click="replaceWith(p)"
							>
								<span class="min-w-0 flex-1">
									<span class="block truncate text-[14px] font-medium text-ink-900">{{ p.employee_name }}</span>
									<span class="block truncate text-[12px] text-ink-500">{{ p.designation || p.employee }}<template v-if="!p.user_id"> · no login</template></span>
								</span>
								<span class="shrink-0 rounded-full px-2 py-0.5 text-[11px] font-semibold" :class="p.present ? 'bg-emerald-50 text-emerald-700' : 'bg-ink-100 text-ink-500'">
									{{ p.present ? "Present" : "No attendance" }}
								</span>
							</button>
						</li>
						<li v-if="!replaceChoices.length" class="py-6 text-center text-[13px] text-ink-500">{{ people.length ? "Nobody matches." : "Loading staff…" }}</li>
					</ul>
					<AppButton class="mt-3" variant="ghost" block @click="replacing = false">Back</AppButton>
				</template>
			</template>
		</BottomSheet>

		<!-- optional rounds of the selected timing -->
		<BottomSheet :open="roundsOpen" :title="`Rounds · ${isToday ? '' : formatDate(data?.date) + ' · '}${selected?.time_label ?? ''}`" @close="roundsOpen = false">
			<p class="mb-3 text-[13px] text-ink-500">
				Both rounds are optional: add them only on the days they are needed. Staff standing at a point in this timing cannot be picked.
				<template v-if="!roster"> The duty list is not made yet; these people are added when it is.</template>
			</p>
			<div class="space-y-3">
				<section class="rounded-xl p-3 ring-1" :class="bikeOn ? 'ring-brand-200 bg-brand-50/40' : 'ring-ink-200'">
					<label class="flex items-center justify-between gap-3">
						<span class="flex items-center gap-2 text-[14px] font-semibold text-ink-900"><Bike class="h-4 w-4" /> Bike round</span>
						<input v-model="bikeOn" type="checkbox" class="h-5 w-5 accent-brand-600" />
					</label>
					<div v-if="bikeOn" class="mt-2.5 grid gap-2 sm:grid-cols-2">
						<label>
							<span class="label text-[12px]">Rider</span>
							<select v-model="rounds.bike_rider" class="input">
								<option :value="null">Choose…</option>
								<option v-for="p in optionsFor(rounds.bike_rider, [rounds.pillion, walker1, walker2])" :key="p.employee" :value="p.employee">
									{{ p.employee_name }}{{ p.present ? "" : " (no attendance)" }}
								</option>
							</select>
						</label>
						<label>
							<span class="label text-[12px]">Pillion</span>
							<select v-model="rounds.pillion" class="input">
								<option :value="null">Choose…</option>
								<option v-for="p in optionsFor(rounds.pillion, [rounds.bike_rider, walker1, walker2])" :key="p.employee" :value="p.employee">
									{{ p.employee_name }}{{ p.present ? "" : " (no attendance)" }}
								</option>
							</select>
						</label>
					</div>
				</section>
				<section class="rounded-xl p-3 ring-1" :class="walkOn ? 'ring-brand-200 bg-brand-50/40' : 'ring-ink-200'">
					<label class="flex items-center justify-between gap-3">
						<span class="flex items-center gap-2 text-[14px] font-semibold text-ink-900"><Footprints class="h-4 w-4" /> Walking round</span>
						<input v-model="walkOn" type="checkbox" class="h-5 w-5 accent-brand-600" />
					</label>
					<div v-if="walkOn" class="mt-2.5 grid gap-2 sm:grid-cols-2">
						<label>
							<span class="label text-[12px]">Person 1</span>
							<select v-model="walker1" class="input">
								<option :value="null">Choose…</option>
								<option v-for="p in optionsFor(walker1, [rounds.bike_rider, rounds.pillion, walker2])" :key="p.employee" :value="p.employee">
									{{ p.employee_name }}{{ p.present ? "" : " (no attendance)" }}
								</option>
							</select>
						</label>
						<label>
							<span class="label text-[12px]">Person 2 (optional)</span>
							<select v-model="walker2" class="input">
								<option :value="null">Nobody</option>
								<option v-for="p in optionsFor(walker2, [rounds.bike_rider, rounds.pillion, walker1])" :key="p.employee" :value="p.employee">
									{{ p.employee_name }}{{ p.present ? "" : " (no attendance)" }}
								</option>
							</select>
						</label>
					</div>
				</section>
			</div>
			<section v-if="otherSlots.length" class="mt-3">
				<h3 class="mb-1.5 text-[12.5px] font-semibold uppercase tracking-wide text-ink-500">Same rounds also for</h3>
				<div class="flex flex-wrap gap-2">
					<label
						v-for="o in otherSlots"
						:key="o.key"
						class="inline-flex cursor-pointer items-center gap-2 rounded-xl px-3 py-1.5 text-[13px] ring-1 transition"
						:class="alsoFor.includes(o.key) ? 'bg-brand-50 ring-brand-300 text-brand-800' : 'ring-ink-200 text-ink-700 hover:bg-ink-50'"
					>
						<input v-model="alsoFor" type="checkbox" :value="o.key" class="h-4 w-4 accent-brand-600" />
						<span class="font-semibold tabular-nums">{{ o.time_label }}</span>
						<span class="max-w-[8rem] truncate text-ink-500">{{ o.slot_label }}</span>
					</label>
				</div>
				<p class="mt-1.5 text-[12px] text-ink-500">Their current rounds are replaced. Switch both rounds off to remove them.</p>
			</section>
			<p v-if="!people.length" class="mt-2 text-[12px] text-ink-400">Loading staff…</p>
			<p v-else-if="data?.last_rounds?.bike_rider && !hasRounds && bikeOn" class="mt-2 text-[12px] text-ink-500">
				Filled in from the last bike round ({{ personName(data.last_rounds.bike_rider) }} + {{ personName(data.last_rounds.pillion) }}).
			</p>
			<AppButton class="mt-4" block :loading="busy === 'rounds'" @click="saveRounds"><Check class="h-4 w-4" /> Save rounds</AppButton>
		</BottomSheet>
	</div>
</template>
