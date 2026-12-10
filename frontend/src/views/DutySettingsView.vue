<script setup lang="ts">
import { ArrowDown, ArrowUp, Clock3, MapPin, Plus, Save, School, Store, Trash2, Users } from "lucide-vue-next"
import { onMounted, ref } from "vue"
import { useRouter } from "vue-router"

import type { DutySettings } from "@/api/duty"
import { LANDMARK_KINDS, getDutySettings, saveDutySettings } from "@/api/duty"
import AppButton from "@/components/ui/AppButton.vue"
import EmptyState from "@/components/ui/EmptyState.vue"
import SkeletonBlock from "@/components/ui/SkeletonBlock.vue"
import { useToasts } from "@/stores/toast"

const router = useRouter()
const toasts = useToasts()
const form = ref<DutySettings | null>(null)
const error = ref("")
const saving = ref(false)

async function load() {
	error.value = ""
	try {
		form.value = await getDutySettings()
	} catch (e) {
		error.value = (e as Error).message
	}
}
onMounted(load)

function move<T>(list: T[], i: number, d: number) {
	const j = i + d
	if (j < 0 || j >= list.length) return
	;[list[i], list[j]] = [list[j]!, list[i]!]
}

function addSlot() {
	const n = form.value!.slots.length + 1
	form.value!.slots.push({ slot_label: `Timing ${n}`, leave_time: "18:00", duty_minutes: 15, staff_count: 0, points: [], is_active: true, members: [] })
}
function addPost() {
	const posts = form.value!.posts
	const last = posts[posts.length - 1]?.position_pct ?? 0
	posts.push({ post_label: `Point ${posts.length + 1}`, distance_m: 0, landmark: "", is_gate: false, side: "Right", position_pct: Math.min(last + 15, 100), is_active: true })
}
function addLandmark() {
	form.value!.landmarks.push({ label: "", kind: "Shop", side: "Right", position_pct: 50 })
}
function setGate(i: number) {
	form.value!.posts.forEach((p, j) => (p.is_gate = j === i ? !p.is_gate : false))
}


async function save() {
	if (!form.value) return
	saving.value = true
	try {
		const { employees: _e, ...rest } = form.value
		const data = { ...rest, slots: rest.slots.map(({ today_positions: _t, ...x }) => x) }
		const employees = form.value.employees
		form.value = { ...(await saveDutySettings(data)), employees }
		toasts.success("Duty settings saved")
		router.push({ name: "duty" })
	} catch (e) {
		toasts.error("Could not save", (e as Error).message)
	} finally {
		saving.value = false
	}
}
</script>

<template>
	<div class="mx-auto max-w-3xl space-y-5 pb-24">
		<div>
			<h1 class="page-title">Duty settings</h1>
			<p class="mt-0.5 text-[13px] text-ink-500">Duty timings, the standing places along the street and the map. Staff for each timing are added from the Duty screen (Add staff).</p>
		</div>

		<div v-if="error" class="card"><EmptyState :icon="Users" title="Could not load duty settings" :body="error" /></div>
		<template v-else-if="!form">
			<SkeletonBlock v-for="i in 3" :key="i" class="h-40 rounded-2xl" />
		</template>

		<template v-else>
			<!-- general -->
			<section class="card space-y-4 p-4 sm:p-5">
				<label class="flex items-center justify-between gap-3">
					<span>
						<span class="block text-[14px] font-semibold text-ink-900">Allocate automatically</span>
						<span class="block text-[12.5px] text-ink-500">Make each timing's duty list from that day's attendance</span>
					</span>
					<input v-model="form.enabled" type="checkbox" class="h-5 w-5 rounded accent-brand-600" />
				</label>
				<div class="grid gap-3 sm:grid-cols-2">
					<label><span class="label">Place</span><input v-model="form.place_name" class="input" maxlength="140" /></label>
					<label><span class="label">Street</span><input v-model="form.street_name" class="input" maxlength="140" /></label>
					<label><span class="label">Street starts at (left end)</span><input v-model="form.street_start" class="input" maxlength="140" placeholder="e.g. Yesunathar Alaya St" /></label>
					<label><span class="label">Street ends at (right end)</span><input v-model="form.street_end" class="input" maxlength="140" placeholder="e.g. 100 Feet Rd" /></label>
					<label>
						<span class="label">Allocate how many minutes before the duty starts</span>
						<input v-model.number="form.generate_before_minutes" type="number" min="0" max="600" class="input" />
					</label>
					<label>
						<span class="label">Staff can confirm from (minutes before)</span>
						<input v-model.number="form.reach_before_minutes" type="number" min="0" max="240" class="input" />
					</label>
				</div>
			</section>

			<!-- timings -->
			<section class="card p-4 sm:p-5">
				<div class="mb-3 flex items-center justify-between">
					<h2 class="flex items-center gap-2 text-[15px] font-semibold text-ink-900"><Clock3 class="h-4 w-4 text-ink-400" /> Duty timings</h2>
					<AppButton size="sm" variant="secondary" :disabled="form.slots.length >= 10" @click="addSlot"><Plus class="h-4 w-4" /> Add</AppButton>
				</div>
				<div class="space-y-2">
					<div v-for="(s, i) in form.slots" :key="i" class="grid grid-cols-[1fr_7rem] items-end gap-2 rounded-xl bg-ink-50 p-2.5 sm:grid-cols-[1fr_8rem_7rem_auto]">
						<label><span class="label text-[12px]">Name</span><input v-model="s.slot_label" class="input" maxlength="60" /></label>
						<label><span class="label text-[12px]">Starts</span><input v-model="s.leave_time" type="time" class="input" /></label>
						<label><span class="label text-[12px]">Duty minutes</span><input v-model.number="s.duty_minutes" type="number" min="5" max="240" class="input" /></label>
						<div class="flex items-center gap-1 pb-1">
							<label class="flex items-center gap-1.5 px-1 text-[12.5px] text-ink-600"><input v-model="s.is_active" type="checkbox" class="h-4 w-4 accent-brand-600" /> Active</label>
							<button type="button" class="rounded-lg p-2 text-ink-400 hover:bg-red-50 hover:text-red-600" aria-label="Remove timing" @click="form.slots.splice(i, 1)"><Trash2 class="h-4 w-4" /></button>
						</div>
					</div>
				</div>
			</section>

			<!-- posts -->
			<section class="card p-4 sm:p-5">
				<div class="mb-1 flex items-center justify-between">
					<h2 class="flex items-center gap-2 text-[15px] font-semibold text-ink-900"><MapPin class="h-4 w-4 text-ink-400" /> Standing points</h2>
					<AppButton size="sm" variant="secondary" :disabled="form.posts.length >= 15" @click="addPost"><Plus class="h-4 w-4" /> Add</AppButton>
				</div>
				<p class="mb-3 text-[12.5px] text-ink-500">As on the map: which side of the street, and how far along it (0 = top end, 100 = bottom end). Mark the point at the tuition gate. Up to 5 staff stand in a timing: choose them with Add staff on the Duty screen.</p>
				<div class="space-y-2">
					<div v-for="(p, i) in form.posts" :key="i" class="grid grid-cols-[1fr_5.5rem_4.5rem] items-end gap-2 rounded-xl bg-ink-50 p-2.5 sm:grid-cols-[1fr_6rem_5rem_auto]">
						<label><span class="label text-[12px]">Point {{ i + 1 }}</span><input v-model="p.post_label" class="input" maxlength="60" /></label>
						<label><span class="label text-[12px]">Side</span><select v-model="p.side" class="input"><option value="Left">Left</option><option value="Right">Right</option></select></label>
						<label><span class="label text-[12px]">Along %</span><input v-model.number="p.position_pct" type="number" min="0" max="100" class="input" /></label>
						<div class="col-span-3 flex items-center gap-1 pb-1 sm:col-span-1">
							<label class="flex items-center gap-1.5 px-1 text-[12.5px] text-ink-600"><input v-model="p.is_active" type="checkbox" class="h-4 w-4 accent-brand-600" /> Active</label>
								<label class="flex items-center gap-1.5 px-1 text-[12.5px] text-ink-600" title="The tuition building is at this point">
									<input :checked="p.is_gate" type="checkbox" class="h-4 w-4 accent-brand-600" @change="setGate(i)" /> <School class="h-3.5 w-3.5" /> Gate
								</label>
							<button type="button" class="rounded-lg p-2 text-ink-400 hover:bg-ink-100" aria-label="Move up" @click="move(form.posts, i, -1)"><ArrowUp class="h-4 w-4" /></button>
							<button type="button" class="rounded-lg p-2 text-ink-400 hover:bg-ink-100" aria-label="Move down" @click="move(form.posts, i, 1)"><ArrowDown class="h-4 w-4" /></button>
							<button type="button" class="rounded-lg p-2 text-ink-400 hover:bg-red-50 hover:text-red-600" aria-label="Remove post" @click="form.posts.splice(i, 1)"><Trash2 class="h-4 w-4" /></button>
						</div>
					</div>
				</div>
			</section>

			<!-- landmarks drawn on the map -->
			<section class="card p-4 sm:p-5">
				<div class="mb-1 flex items-center justify-between">
					<h2 class="flex items-center gap-2 text-[15px] font-semibold text-ink-900"><Store class="h-4 w-4 text-ink-400" /> Landmarks on the map</h2>
					<AppButton size="sm" variant="secondary" :disabled="form.landmarks.length >= 30" @click="addLandmark"><Plus class="h-4 w-4" /> Add</AppButton>
				</div>
				<p class="mb-3 text-[12.5px] text-ink-500">Shops and buildings drawn beside the street so staff can find their point. Same side and "along %" as the points.</p>
				<div v-if="!form.landmarks.length" class="rounded-xl border border-dashed border-ink-200 p-4 text-center text-[13px] text-ink-500">No landmarks yet.</div>
				<div class="space-y-2">
					<div v-for="(l, i) in form.landmarks" :key="i" class="grid grid-cols-[1fr_5.5rem_4.5rem] items-end gap-2 rounded-xl bg-ink-50 p-2.5 sm:grid-cols-[1fr_7rem_6rem_5rem_auto]">
						<label><span class="label text-[12px]">Name</span><input v-model="l.label" class="input" maxlength="60" placeholder="e.g. Juice shop" /></label>
						<label class="order-last col-span-2 sm:order-none sm:col-span-1">
							<span class="label text-[12px]">Kind</span>
							<select v-model="l.kind" class="input"><option v-for="k in LANDMARK_KINDS" :key="k" :value="k">{{ k }}</option></select>
						</label>
						<label><span class="label text-[12px]">Side</span><select v-model="l.side" class="input"><option value="Left">Left</option><option value="Right">Right</option></select></label>
						<label><span class="label text-[12px]">Along %</span><input v-model.number="l.position_pct" type="number" min="0" max="100" class="input" /></label>
						<div class="order-last flex items-end justify-end pb-1 sm:order-none">
							<button type="button" class="rounded-lg p-2 text-ink-400 hover:bg-red-50 hover:text-red-600" aria-label="Remove landmark" @click="form.landmarks.splice(i, 1)"><Trash2 class="h-4 w-4" /></button>
						</div>
					</div>
				</div>
			</section>

			<div class="fixed inset-x-0 bottom-[calc(env(safe-area-inset-bottom)+4.5rem)] z-20 px-4 lg:bottom-6 lg:left-auto lg:right-8 lg:px-0">
				<AppButton size="lg" class="w-full shadow-pop lg:w-auto" :loading="saving" @click="save"><Save class="h-4 w-4" /> Save duty settings</AppButton>
			</div>
		</template>

	</div>
</template>
