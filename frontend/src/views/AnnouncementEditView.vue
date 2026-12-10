<script setup lang="ts">
import { FileText, Loader2, Music, Paperclip, Save, Send, X } from "lucide-vue-next"
import { computed, onMounted, reactive, ref, watch } from "vue"
import { onBeforeRouteLeave, useRouter } from "vue-router"

import { ANNOUNCEMENT_CATEGORIES, AUDIENCES, getAnnouncement, pickEmployees, publishAnnouncement, saveAnnouncement } from "@/api/engagement"
import type { AnnouncementPriority } from "@/api/engagement"
import { uploadAttachment } from "@/api/helpdesk"
import type { AttachmentRef } from "@/api/types"
import AttachmentPicker from "@/components/AttachmentPicker.vue"
import AppButton from "@/components/ui/AppButton.vue"
import MultiSelect from "@/components/ui/MultiSelect.vue"
import type { MultiOption } from "@/components/ui/MultiSelect.vue"
import SkeletonBlock from "@/components/ui/SkeletonBlock.vue"
import { useAttachments } from "@/composables/useAttachments"
import { useConfirm } from "@/stores/confirm"
import { useSession } from "@/stores/session"
import { useToasts } from "@/stores/toast"

const props = defineProps<{ name?: string }>()
const router = useRouter()
const session = useSession()
const toasts = useToasts()
const confirm = useConfirm()
const photos = useAttachments(6)

const form = reactive({
	title: "",
	description: "",
	category: "General",
	priority: "Normal" as AnnouncementPriority,
	target_audience: "All Staff",
	publish_date: "",
	expiry_date: "",
	pinned: false,
	require_acknowledgement: false,
})
const pickedDepartments = ref<string[]>([])
const pickedEmployees = ref<string[]>([])
const pickedNames = ref<Record<string, string>>({}) // names of saved picks, until the active list loads
const status = ref("Draft")
const existing = ref<{ attachment_type: string; file_url: string; duration?: number | null }[]>([])
const docs = ref<{ id: number; name: string; ref?: AttachmentRef; busy: boolean; error?: string }[]>([])
const loading = ref(!!props.name)
const saving = ref(false)
const dirty = ref(false)
const done = ref(false)
const locked = computed(() => status.value !== "Draft") // audience is fixed once published
const audioMax = computed(() => session.boot?.limits?.announcement_audio_max_seconds ?? 300)
// one audio clip per announcement: an existing one must be removed before adding another
const hasExistingAudio = computed(() => existing.value.some((x) => x.attachment_type === "Voice"))

function toLocal(v: string | null | undefined) {
	return v ? v.replace(" ", "T").slice(0, 16) : ""
}
onMounted(async () => {
	if (!props.name) return
	try {
		const a = await getAnnouncement(props.name)
		Object.assign(form, {
			title: a.title,
			description: a.description,
			category: a.category,
			priority: a.priority,
			target_audience: a.target_audience === "Specific Department" ? "Specific Departments" : (a.target_audience ?? "All Staff"),
			publish_date: toLocal(a.publish_date),
			expiry_date: toLocal(a.expiry_date),
			pinned: !!a.pinned,
			require_acknowledgement: !!a.require_acknowledgement,
		})
		pickedDepartments.value = a.selected_departments ?? (a.department ? [a.department] : [])
		pickedEmployees.value = (a.selected_employees ?? []).map((e) => e.employee)
		pickedNames.value = Object.fromEntries((a.selected_employees ?? []).map((e) => [e.employee, e.employee_name]))
		existing.value = a.raw_attachments ?? []
		status.value = a.status
	} catch (e) {
		toasts.error("Could not load", (e as Error).message)
	} finally {
		loading.value = false
		window.setTimeout(() => (dirty.value = false))
	}
})
watch([form, pickedDepartments, pickedEmployees, docs, () => photos.items.value.length], () => (dirty.value = true), { deep: true })

// audience pickers
const departmentOptions = computed<MultiOption[]>(() => (session.boot?.options?.departments ?? []).map((d) => ({ value: d, label: d })))
const employeeOptions = ref<MultiOption[]>([])
const employeesLoading = ref(false)
let employeesLoaded = false
async function loadEmployees() {
	if (employeesLoaded || employeesLoading.value) return
	employeesLoading.value = true
	try {
		// the server returns Active employees (with a login) only
		const rows = await pickEmployees("")
		employeeOptions.value = rows.map((e) => ({ value: e.name, label: e.employee_name, hint: [e.designation, e.department].filter(Boolean).join(" · ") || e.name }))
		employeesLoaded = true
		const active = new Set(rows.map((e) => e.name))
		const gone = pickedEmployees.value.filter((n) => !active.has(n))
		if (gone.length && !locked.value) {
			pickedEmployees.value = pickedEmployees.value.filter((n) => active.has(n))
			toasts.push("info", `Removed ${gone.map((n) => pickedNames.value[n] ?? n).join(", ")}: no longer an active employee.`)
		}
	} catch (e) {
		toasts.error("Could not load employees", (e as Error).message)
	} finally {
		employeesLoading.value = false
	}
}
watch(
	() => form.target_audience,
	(aud) => aud === "Selected Employees" && !loading.value && loadEmployees(),
)
watch(loading, (l) => !l && form.target_audience === "Selected Employees" && loadEmployees())

// PDFs
let seq = 0
async function addPdf(e: Event) {
	const input = e.target as HTMLInputElement
	for (const file of Array.from(input.files ?? [])) {
		const item = reactive({ id: ++seq, name: file.name, busy: true } as { id: number; name: string; ref?: AttachmentRef; busy: boolean; error?: string })
		docs.value.push(item)
		try {
			const res = await uploadAttachment(file, file.name, "File").promise
			item.ref = { file: res.file }
		} catch (err) {
			item.error = (err as Error).message
		} finally {
			item.busy = false
		}
	}
	input.value = ""
}

function values() {
	return {
		...form,
		selected_departments: form.target_audience === "Specific Departments" ? pickedDepartments.value : [],
		selected_employees: form.target_audience === "Selected Employees" ? pickedEmployees.value : [],
		publish_date: form.publish_date ? form.publish_date.replace("T", " ") + ":00" : null,
		expiry_date: form.expiry_date ? form.expiry_date.replace("T", " ") + ":00" : null,
	}
}
async function save(andPublish = false) {
	if (!form.title.trim() || !form.description.trim()) {
		toasts.error("Add a title and the announcement text")
		return
	}
	if (!locked.value && form.target_audience === "Specific Departments" && !pickedDepartments.value.length) {
		toasts.error("Choose at least one department")
		return
	}
	if (!locked.value && form.target_audience === "Selected Employees" && !pickedEmployees.value.length) {
		toasts.error("Choose at least one employee")
		return
	}
	if (photos.busy.value || docs.value.some((d) => d.busy)) {
		toasts.push("info", "Wait for the uploads to finish.")
		return
	}
	if (andPublish && !(await confirm.ask({ title: "Publish now?", body: "Everyone in the audience will be notified. The audience can't be changed afterwards.", confirmLabel: "Publish" }))) return
	saving.value = true
	try {
		const refs = [...photos.refs.value, ...docs.value.filter((d) => d.ref).map((d) => d.ref!)]
		const res = await saveAnnouncement(values(), props.name ?? null, refs, props.name ? existing.value.map((x) => x.file_url) : undefined)
		if (andPublish) {
			const p = await publishAnnouncement(res.name)
			toasts.success("Published", `Sent to ${p.target_count} people.`)
		} else toasts.success(status.value === "Draft" ? "Draft saved" : "Changes saved")
		done.value = true
		router.replace({ name: "announcement", params: { name: res.name } })
	} catch (e) {
		toasts.error("Could not save", (e as Error).message)
	} finally {
		saving.value = false
	}
}
onBeforeRouteLeave(async () => {
	if (done.value || !dirty.value) return true
	return confirm.ask({ title: "Discard changes?", confirmLabel: "Discard", cancelLabel: "Keep editing", tone: "danger" })
})
</script>

<template>
	<div v-if="loading" class="mx-auto max-w-2xl space-y-4"><SkeletonBlock class="h-8 w-1/2" /><SkeletonBlock class="h-80" /></div>
	<form v-else class="mx-auto max-w-2xl space-y-4 pb-24 lg:pb-0" novalidate @submit.prevent="save(false)">
		<h1 class="page-title hidden lg:block">{{ name ? "Edit announcement" : "New announcement" }}</h1>

		<div class="card space-y-4 p-5 sm:p-6">
			<div>
				<label for="a-title" class="label">Title</label>
				<input id="a-title" v-model="form.title" maxlength="140" class="input" placeholder="e.g. Staff meeting on Friday at 4pm" />
			</div>
			<div>
				<label for="a-desc" class="label">Announcement</label>
				<textarea id="a-desc" v-model="form.description" rows="7" maxlength="10000" class="input" placeholder="Write the details…" />
			</div>
			<div class="grid grid-cols-2 gap-3">
				<div>
					<label for="a-cat" class="label">Category</label>
					<select id="a-cat" v-model="form.category" class="input">
						<option v-for="c in ANNOUNCEMENT_CATEGORIES" :key="c" :value="c">{{ c }}</option>
					</select>
				</div>
				<div>
					<label for="a-pri" class="label">Priority</label>
					<select id="a-pri" v-model="form.priority" class="input">
						<option>Normal</option><option>Important</option><option>Critical</option>
					</select>
				</div>
			</div>
			<div class="flex flex-col gap-2.5 sm:flex-row sm:gap-6">
				<label class="flex items-center gap-2.5 text-[14px] text-ink-700"><input v-model="form.pinned" type="checkbox" class="h-5 w-5 rounded border-ink-300 text-brand-600" /> Pin to the top</label>
				<label class="flex items-center gap-2.5 text-[14px] text-ink-700"><input v-model="form.require_acknowledgement" type="checkbox" class="h-5 w-5 rounded border-ink-300 text-brand-600" /> Ask staff to acknowledge</label>
			</div>
		</div>

		<div class="card space-y-4 p-5 sm:p-6">
			<p class="label !mb-0">Audience</p>
			<p v-if="locked" class="rounded-xl bg-ink-50 px-3.5 py-2.5 text-[13px] text-ink-600">Already published to: <b>{{ form.target_audience }}</b><template v-if="form.target_audience === 'Specific Departments' && pickedDepartments.length"> ({{ pickedDepartments.join(", ") }})</template
				><template v-if="form.target_audience === 'Selected Employees' && pickedEmployees.length"> ({{ pickedEmployees.map((n) => pickedNames[n] ?? n).join(", ") }})</template>. The audience can't change now.</p>
			<template v-else>
				<div class="flex flex-wrap gap-2">
					<label
						v-for="aud in AUDIENCES"
						:key="aud"
						class="cursor-pointer rounded-full border px-3 py-1.5 text-[13px] font-medium"
						:class="form.target_audience === aud ? 'border-brand-500 bg-brand-50 text-brand-800' : 'border-ink-200 text-ink-600'"
					>
						<input v-model="form.target_audience" type="radio" :value="aud" class="sr-only" />{{ aud }}
					</label>
				</div>
				<MultiSelect
					v-if="form.target_audience === 'Specific Departments'"
					v-model="pickedDepartments"
					:options="departmentOptions"
					noun="department"
					placeholder="Choose departments"
					search-placeholder="Search departments"
					empty-text="No department matches"
				/>
				<MultiSelect
					v-if="form.target_audience === 'Selected Employees'"
					v-model="pickedEmployees"
					:options="employeeOptions"
					:loading="employeesLoading"
					noun="employee"
					placeholder="Choose employees"
					search-placeholder="Search by name, department or ID"
					empty-text="No active employee matches"
				/>
				<p v-if="form.target_audience === 'Selected Employees'" class="text-xs text-ink-500">Only active employees are listed.</p>
			</template>
			<div class="sm:max-w-xs">
				<label for="a-pub" class="label">Publish at <span class="font-normal text-ink-400">(empty = now)</span></label>
				<input id="a-pub" v-model="form.publish_date" type="datetime-local" class="input" :disabled="locked" />
			</div>
		</div>

		<div class="card space-y-3 p-5 sm:p-6">
			<p class="label !mb-0">Attachments <span class="font-normal text-ink-400">(photos, audio or PDF)</span></p>
			<ul v-if="existing.length" class="space-y-1.5">
				<li v-for="x in existing" :key="x.file_url" class="flex items-center gap-2 rounded-lg bg-ink-50 px-3 py-2 text-[13px] text-ink-700">
					<component :is="x.attachment_type === 'Voice' ? Music : Paperclip" class="h-4 w-4 text-ink-400" /><span class="min-w-0 flex-1 truncate">{{ x.attachment_type === "Voice" ? "Audio" : x.attachment_type }} · {{ x.file_url.split("/").pop() }}</span>
					<button type="button" class="rounded p-1 hover:bg-ink-200" aria-label="Remove attachment" @click="existing = existing.filter((y) => y !== x)"><X class="h-4 w-4" /></button>
				</li>
			</ul>
			<AttachmentPicker :attachments="photos" :max-photos="6" :voice-max-seconds="hasExistingAudio ? 0 : audioMax" compact>
				<template #tiles>
					<label class="flex h-[4.5rem] w-[4.5rem] cursor-pointer flex-col items-center justify-center gap-1 rounded-xl border border-dashed border-ink-300 bg-white text-ink-500 transition hover:border-brand-400 hover:text-brand-600 focus-within:border-brand-400 sm:h-24 sm:w-24">
						<FileText class="h-5 w-5" aria-hidden="true" />
						<span class="text-[11px] font-medium">Add PDF</span>
						<input type="file" accept="application/pdf" multiple class="sr-only" @change="addPdf" />
					</label>
				</template>
			</AttachmentPicker>
			<ul v-if="docs.length" class="space-y-1.5">
				<li v-for="d in docs" :key="d.id" class="flex items-center gap-2 rounded-lg border border-ink-200 px-3 py-2 text-[13px]">
					<Loader2 v-if="d.busy" class="h-4 w-4 animate-spin text-ink-400" /><FileText v-else class="h-4 w-4" :class="d.error ? 'text-red-500' : 'text-brand-600'" />
					<span class="min-w-0 flex-1 truncate">{{ d.name }}</span>
					<span v-if="d.error" class="text-xs text-red-600">{{ d.error }}</span>
					<button type="button" class="rounded p-1 hover:bg-ink-100" aria-label="Remove" @click="docs = docs.filter((x) => x.id !== d.id)"><X class="h-4 w-4" /></button>
				</li>
			</ul>
		</div>

		<div class="fixed inset-x-0 bottom-0 z-30 flex items-center justify-end gap-2 border-t border-ink-200/70 bg-white/95 px-4 pt-3 pb-[calc(env(safe-area-inset-bottom)+0.75rem)] backdrop-blur-md lg:static lg:border-0 lg:bg-transparent lg:p-0">
			<AppButton type="submit" variant="secondary" size="lg" :loading="saving" class="flex-1 sm:flex-none"><Save class="h-4 w-4" /> {{ status === "Draft" ? "Save draft" : "Save" }}</AppButton>
			<AppButton v-if="status === 'Draft'" size="lg" :loading="saving" class="flex-1 sm:flex-none" @click="save(true)"><Send class="h-4 w-4" /> Publish</AppButton>
		</div>
	</form>
</template>
