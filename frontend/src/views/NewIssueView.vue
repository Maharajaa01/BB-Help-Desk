<script setup lang="ts">
import { AlertTriangle, ArrowLeft, Bug, CheckCircle2, Clock, Code2, FileText, Lightbulb, Loader2, Lock, Smartphone, Sparkles, Users, X } from "lucide-vue-next"
import { computed, reactive, ref, watch } from "vue"
import { onBeforeRouteLeave, useRoute, useRouter } from "vue-router"

import { createIssue, uploadAttachment } from "@/api/helpdesk"
import type { AttachmentRef, IssueType, Priority, RequestType, Visibility } from "@/api/types"
import AttachmentPicker from "@/components/AttachmentPicker.vue"
import ProjectSelect from "@/components/ProjectSelect.vue"
import AppButton from "@/components/ui/AppButton.vue"
import SegmentedControl from "@/components/ui/SegmentedControl.vue"
import UserAvatar from "@/components/ui/UserAvatar.vue"
import { useAttachments } from "@/composables/useAttachments"
import { appIcon } from "@/lib/apps"
import { useConfirm } from "@/stores/confirm"
import { useSession } from "@/stores/session"
import { useToasts } from "@/stores/toast"

/** "app" = Report App Issue: a problem or feature request in one of the academy apps */
type Mode = "problem" | "idea" | "app"

const route = useRoute()
const router = useRouter()
const session = useSession()
const toasts = useToasts()
const confirm = useConfirm()

const limits = session.boot?.limits
const maxPhotos = limits?.issue_max_photos ?? 6
const attachments = useAttachments(maxPhotos)
const MAX_DOCS = 5

// PDFs (uploaded straight away, like photos; claimed when the report is submitted)
type Doc = { id: number; name: string; ref?: AttachmentRef; busy: boolean; error?: string }
const docs = ref<Doc[]>([])
let docSeq = 0
async function addPdf(e: Event) {
	const input = e.target as HTMLInputElement
	const files = Array.from(input.files ?? [])
	input.value = ""
	const room = MAX_DOCS - docs.value.length
	if (files.length > room) toasts.error(`You can add up to ${MAX_DOCS} PDFs`)
	for (const file of files.slice(0, Math.max(0, room))) {
		const item = reactive<Doc>({ id: ++docSeq, name: file.name, busy: true })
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
}
const docsBusy = computed(() => docs.value.some((d) => d.busy))
const options = session.boot?.options ?? { departments: [], classes: [] }
const employee = session.boot?.employee
// The MD would be the only reader of an "MD only" report, so the MD gets "Software Developer" instead.
const isMd = computed(() => session.roles.md)
const privateOption = computed(() =>
	isMd.value
		? { value: "Software Developer" as Visibility, title: "Share with Software Developer", body: "You and the Software Developer. Managers cannot see it.", icon: Code2 }
		: { value: "MD Only" as Visibility, title: "Confidential: MD only", body: "Only the MD can see this. Managers cannot.", icon: Lock },
)

const mode = ref<Mode>(route.query.mode === "idea" ? "idea" : route.query.mode === "app" ? "app" : "problem")
const apps = options.apps ?? []
const form = reactive({
	issue_type: (mode.value === "idea" ? "Suggestion" : "Complaint") as IssueType,
	priority: (mode.value === "idea" ? "Idea / Feedback" : "Normal") as Priority,
	subject: "",
	description: "",
	helpdesk_class: "",
	visibility: "Management Team" as Visibility,
	// optional; preset when reporting from a project's page
	project: typeof route.query.project === "string" ? route.query.project : "",
	// Report App Issue only
	app_name: typeof route.query.app === "string" && apps.includes(route.query.app) ? route.query.app : "",
	request_type: (route.query.type === "feature" ? "Feature Request" : "Issue") as RequestType,
})
const errors = reactive({ subject: "", description: "", app_name: "" })
const feature = computed(() => mode.value === "app" && form.request_type === "Feature Request")
const requestOptions = [
	{ value: "Issue" as RequestType, label: "Issue" },
	{ value: "Feature Request" as RequestType, label: "Feature request" },
]
const submitting = ref(false)
const submitted = ref<{ name: string } | null>(null)

watch(mode, (m) => {
	form.issue_type = m === "idea" ? "Suggestion" : "Complaint"
	form.priority = m === "idea" ? "Idea / Feedback" : "Normal"
	router.replace({ query: { ...route.query, mode: m } })
})
// the "Report a problem instead" link reuses this view: follow the URL
watch(
	() => route.query.mode,
	(q) => {
		const m: Mode = q === "app" ? "app" : q === "idea" ? "idea" : "problem"
		if (m !== mode.value) mode.value = m
	},
)

const typeOptions = computed(() =>
	mode.value === "idea"
		? [
				{ value: "Suggestion" as IssueType, label: "Suggestion" },
				{ value: "Feedback" as IssueType, label: "Feedback" },
			]
		: [
				{ value: "Complaint" as IssueType, label: "Complaint" },
				{ value: "Struggle" as IssueType, label: "Struggle" },
			],
)

const dirty = computed(() => !!(form.subject.trim() || form.description.trim() || attachments.items.value.length || docs.value.length))

function validate(): boolean {
	errors.subject = form.subject.trim() ? "" : "Please add a short title."
	errors.description = form.description.trim()
		? ""
		: mode.value === "idea" || feature.value
			? "Please describe your idea."
			: "Please describe what happened."
	errors.app_name = mode.value !== "app" || form.app_name ? "" : "Please choose the app."
	if (errors.app_name) document.getElementById("app-picker")?.scrollIntoView({ behavior: "smooth", block: "center" })
	return !errors.subject && !errors.description && !errors.app_name
}

async function submit() {
	if (!validate()) return
	if (attachments.busy.value || docsBusy.value) {
		toasts.push("info", "Please wait for the attachments to finish uploading.")
		return
	}
	if (attachments.failed.value || docs.value.some((d) => d.error)) {
		toasts.error("Some attachments did not upload", "Retry or remove them, then submit again.")
		return
	}
	submitting.value = true
	try {
		const app = mode.value === "app"
		const res = await createIssue({
			subject: form.subject.trim(),
			description: form.description.trim(),
			issue_type: form.issue_type,
			// app issues: the server sets type, visibility (Software Developer + MD) and, for feature requests, priority
			priority: feature.value ? "Idea / Feedback" : form.priority,
			visibility: app ? "Software Developer" : form.visibility,
			helpdesk_class: app ? null : form.helpdesk_class || null,
			project: form.project || null,
			app_name: app ? form.app_name : null,
			request_type: app ? form.request_type : null,
			attachments: [...attachments.refs.value, ...docs.value.filter((d) => d.ref).map((d) => d.ref!)],
		})
		submitted.value = { name: res.name }
		window.scrollTo({ top: 0 })
	} catch (e) {
		toasts.error("Could not submit", (e as Error).message)
	} finally {
		submitting.value = false
	}
}

function startAnother() {
	submitted.value = null
	form.subject = ""
	form.description = ""
	form.visibility = "Management Team"
	attachments.reset()
	docs.value = []
}

onBeforeRouteLeave(async () => {
	if (submitted.value || !dirty.value) return true
	return confirm.ask({
		title: "Discard this report?",
		body: "What you've written and any photos, voice notes or PDFs will be lost.",
		confirmLabel: "Discard",
		cancelLabel: "Keep editing",
		tone: "danger",
	})
})
</script>

<template>
	<!-- success -->
	<div v-if="submitted" class="mx-auto max-w-lg py-6 sm:py-12">
		<div class="card animate-scale-in px-6 py-10 text-center">
			<div class="mx-auto flex h-14 w-14 items-center justify-center rounded-full bg-emerald-50">
				<CheckCircle2 class="h-8 w-8 text-emerald-600" aria-hidden="true" />
			</div>
			<h1 class="mt-5 text-xl font-semibold text-ink-900">
				{{ mode === "idea" ? "Thanks for sharing your idea!" : feature ? "Your feature request has been sent" : "Your report has been sent" }}
			</h1>
			<p class="mx-auto mt-2 max-w-sm text-[14px] leading-relaxed text-ink-500">
				<template v-if="mode === 'app'">The Software Developer and the MD have been notified about {{ form.app_name }}. </template>
				<template v-else-if="form.visibility === 'MD Only'">Only the MD can see it. </template>
				<template v-else-if="form.visibility === 'Software Developer'">It has been shared with the Software Developer. </template>
				<template v-else-if="mode === 'idea'">It will be looked at in the weekly review. </template>
				<template v-else-if="form.priority === 'Urgent'">Management has been alerted. </template>
				<template v-else>The management team will look into it. </template>
				You can follow its progress any time.
			</p>
			<p class="mt-4 font-mono text-[13px] text-ink-500">{{ submitted.name }}</p>
			<div class="mt-7 flex flex-col gap-2 sm:flex-row sm:justify-center">
				<RouterLink :to="{ name: 'issue', params: { name: submitted.name } }" custom v-slot="{ navigate }">
					<AppButton @click="navigate">View {{ mode === "idea" || feature ? "request" : "issue" }}</AppButton>
				</RouterLink>
				<AppButton variant="secondary" @click="startAnother">Submit another</AppButton>
			</div>
		</div>
	</div>

	<form v-else class="mx-auto max-w-2xl space-y-4 pb-24 sm:space-y-5 lg:pb-0" novalidate @submit.prevent="submit">
		<div>
			<RouterLink :to="{ name: 'home' }" class="hidden items-center gap-1 text-[13px] font-medium text-ink-500 hover:text-ink-800 lg:inline-flex">
				<ArrowLeft class="h-4 w-4" /> Back
			</RouterLink>
			<div class="flex flex-wrap items-center justify-between gap-3 lg:mt-3">
				<h1 class="page-title hidden lg:block">{{ mode === "idea" ? "Share an idea" : mode === "app" ? "Report an app issue" : "Report a problem" }}</h1>
				<RouterLink v-if="mode === 'app'" :to="{ name: 'new', query: { mode: 'problem' } }" class="inline-flex items-center gap-1.5 text-[13px] font-medium text-rose-700 hover:underline">
					<AlertTriangle class="h-4 w-4" /> Not about an app? Report a problem instead
				</RouterLink>
				<RouterLink v-else :to="{ name: 'suggestion-new' }" class="inline-flex items-center gap-1.5 text-[13px] font-medium text-amber-700 hover:underline">
					<Lightbulb class="h-4 w-4" /> Have an idea instead? Share it on the ideas board
				</RouterLink>
			</div>
		</div>

		<!-- reporter is taken from the login; nobody types their name or phone -->
		<div class="flex items-center gap-3 rounded-2xl bg-white/70 px-4 py-3 ring-1 ring-ink-200/70">
			<UserAvatar :name="session.displayName" size="md" />
			<div class="min-w-0 text-[13px]">
				<p class="text-ink-500">Submitting as</p>
				<p class="truncate font-medium text-ink-900">
					{{ session.displayName }}<span v-if="employee?.designation" class="font-normal text-ink-500"> · {{ employee.designation }}</span>
				</p>
			</div>
		</div>

		<div class="card space-y-5 p-5 sm:p-6">
			<template v-if="mode === 'app'">
				<fieldset id="app-picker">
					<legend class="label">Which app?</legend>
					<div class="grid grid-cols-2 gap-2 sm:grid-cols-3">
						<label
							v-for="a in apps"
							:key="a"
							class="flex cursor-pointer items-center gap-2.5 rounded-xl border p-3 transition"
							:class="form.app_name === a ? 'border-indigo-300 bg-indigo-50/60 ring-2 ring-indigo-200' : 'border-ink-200 hover:border-ink-300'"
						>
							<input v-model="form.app_name" type="radio" name="app" :value="a" class="sr-only" @change="errors.app_name = ''" />
							<span
								class="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg"
								:class="form.app_name === a ? 'bg-indigo-600 text-white' : 'bg-ink-100 text-ink-500'"
							>
								<component :is="appIcon(a)" class="h-[18px] w-[18px]" aria-hidden="true" />
							</span>
							<span class="text-[13px] font-medium leading-snug text-ink-900">{{ a }}</span>
						</label>
					</div>
					<p v-if="errors.app_name" class="mt-1.5 text-[13px] text-red-600">{{ errors.app_name }}</p>
				</fieldset>
				<div>
					<span class="label">Is it a problem or a new feature?</span>
					<SegmentedControl v-model="form.request_type" :options="requestOptions" label="Request type" />
					<p class="mt-1.5 flex items-center gap-1.5 text-xs text-ink-500">
						<template v-if="feature"><Sparkles class="h-3.5 w-3.5" /> Something new you'd like the app to do.</template>
						<template v-else><Bug class="h-3.5 w-3.5" /> Something in the app is broken, wrong or not working.</template>
					</p>
				</div>
			</template>
			<div v-else>
				<span class="label">{{ mode === "idea" ? "What kind of idea?" : "What kind of problem?" }}</span>
				<SegmentedControl v-model="form.issue_type" :options="typeOptions" label="Type" />
			</div>

			<fieldset v-if="mode === 'problem' || (mode === 'app' && !feature)">
				<legend class="label">How urgent is it?</legend>
				<div class="grid gap-2 sm:grid-cols-2">
					<label
						v-for="p in [
							{ value: 'Urgent', title: 'Urgent', body: mode === 'app' ? 'I cannot do my work, e.g. the app does not open or save.' : 'Needs attention right now, e.g. safety or a class cannot run.', icon: AlertTriangle, on: 'border-red-300 bg-red-50/60 ring-red-200', ic: 'text-red-600' },
							{ value: 'Normal', title: 'Normal', body: 'Should be sorted out within a day.', icon: Clock, on: 'border-brand-300 bg-brand-50/50 ring-brand-200', ic: 'text-brand-600' },
						]"
						:key="p.value"
						class="flex cursor-pointer gap-3 rounded-xl border p-3.5 transition"
						:class="form.priority === p.value ? `${p.on} ring-2` : 'border-ink-200 hover:border-ink-300'"
					>
						<input v-model="form.priority" type="radio" name="priority" :value="p.value" class="sr-only" />
						<component :is="p.icon" class="mt-0.5 h-5 w-5 shrink-0" :class="form.priority === p.value ? p.ic : 'text-ink-400'" />
						<span>
							<span class="block text-[14px] font-medium text-ink-900">{{ p.title }}</span>
							<span class="mt-0.5 block text-xs leading-relaxed text-ink-500">{{ p.body }}</span>
						</span>
					</label>
				</div>
			</fieldset>

			<div>
				<label for="subject" class="label">Title</label>
				<input
					id="subject"
					v-model="form.subject"
					class="input"
					:class="errors.subject && 'border-red-400'"
					maxlength="140"
					autocomplete="off"
					:placeholder="
						mode === 'idea'
							? 'e.g. Weekly doubt-clearing hour for class 10'
							: feature
								? 'e.g. Export the fee report to Excel'
								: mode === 'app'
									? 'e.g. Attendance does not save for class 8'
									: 'e.g. Projector not working in Room 3'
					"
					:aria-invalid="!!errors.subject"
					@input="errors.subject = ''"
				/>
				<p v-if="errors.subject" class="mt-1.5 text-[13px] text-red-600">{{ errors.subject }}</p>
			</div>

			<div>
				<label for="description" class="label">{{ mode === "idea" ? "Your idea" : feature ? "What should the app do?" : "What happened?" }}</label>
				<textarea
					id="description"
					v-model="form.description"
					rows="5"
					maxlength="5000"
					class="input resize-y leading-relaxed"
					:class="errors.description && 'border-red-400'"
					:placeholder="
						mode === 'idea'
							? 'Describe your idea and how it would help.'
							: feature
								? 'Describe the feature and how it would help your work.'
								: mode === 'app'
									? 'Which screen? What did you do, and what went wrong? A screenshot helps a lot.'
									: 'Describe the problem. When did it start? Who is affected?'
					"
					:aria-invalid="!!errors.description"
					@input="errors.description = ''"
				/>
				<div class="mt-1.5 flex justify-between text-[13px]">
					<span class="text-red-600">{{ errors.description }}</span>
					<span class="text-xs text-ink-400">{{ form.description.length }}/5000</span>
				</div>
			</div>

			<div class="grid gap-4 sm:grid-cols-2">
				<ProjectSelect id="issue-project" v-model="form.project" />
				<div v-if="options.classes.length && mode !== 'app'">
					<label for="class" class="label">Class <span class="font-normal text-ink-400">(optional)</span></label>
					<select id="class" v-model="form.helpdesk_class" class="input">
						<option value="">Not specific</option>
						<option v-for="c in options.classes" :key="c" :value="c">{{ c }}</option>
					</select>
				</div>
			</div>

			<div>
				<span class="label">Photos, PDFs or a voice note <span class="font-normal text-ink-400">(optional)</span></span>
				<AttachmentPicker :attachments="attachments" :max-photos="maxPhotos" :voice-max-seconds="limits?.voice_max_seconds ?? 120">
					<template #tiles>
						<label
							v-if="docs.length < MAX_DOCS"
							class="flex h-[4.5rem] w-[4.5rem] cursor-pointer flex-col items-center justify-center gap-1 rounded-xl border border-dashed border-ink-300 bg-white text-ink-500 transition hover:border-brand-400 hover:text-brand-600 focus-within:border-brand-400 sm:h-24 sm:w-24"
						>
							<FileText class="h-5 w-5" aria-hidden="true" />
							<span class="text-[11px] font-medium">Add PDF</span>
							<input type="file" accept="application/pdf" multiple class="sr-only" @change="addPdf" />
						</label>
					</template>
				</AttachmentPicker>
				<ul v-if="docs.length" class="mt-3 space-y-1.5">
					<li v-for="d in docs" :key="d.id" class="flex items-center gap-2 rounded-lg border border-ink-200 px-3 py-2 text-[13px]">
						<Loader2 v-if="d.busy" class="h-4 w-4 animate-spin text-ink-400" /><FileText v-else class="h-4 w-4" :class="d.error ? 'text-red-500' : 'text-brand-600'" />
						<span class="min-w-0 flex-1 truncate">{{ d.name }}</span>
						<span v-if="d.error" class="text-xs text-red-600">{{ d.error }}</span>
						<button type="button" class="rounded p-1 hover:bg-ink-100" aria-label="Remove PDF" @click="docs = docs.filter((x) => x.id !== d.id)"><X class="h-4 w-4" /></button>
					</li>
				</ul>
			</div>
		</div>

		<div v-if="mode === 'app'" class="flex items-start gap-3 rounded-2xl bg-indigo-50/70 px-4 py-3.5 ring-1 ring-indigo-200/70">
			<Code2 class="mt-0.5 h-5 w-5 shrink-0 text-indigo-600" aria-hidden="true" />
			<p class="text-[13px] leading-relaxed text-indigo-900">
				<span class="font-medium">Goes to the Software Developer and the MD.</span> You can chat with them on the request and follow it until it's fixed.
			</p>
		</div>

		<fieldset v-else class="card p-5 sm:p-6">
			<legend class="sr-only">Who can see this?</legend>
			<p class="label">Who can see this?</p>
			<div class="grid gap-2 sm:grid-cols-2">
				<label
					class="flex cursor-pointer gap-3 rounded-xl border p-3.5 transition"
					:class="form.visibility === 'Management Team' ? 'border-brand-300 bg-brand-50/50 ring-2 ring-brand-200' : 'border-ink-200 hover:border-ink-300'"
				>
					<input v-model="form.visibility" type="radio" name="visibility" value="Management Team" class="sr-only" />
					<Users class="mt-0.5 h-5 w-5 shrink-0" :class="form.visibility === 'Management Team' ? 'text-brand-600' : 'text-ink-400'" />
					<span>
						<span class="block text-[14px] font-medium text-ink-900">Management team</span>
						<span class="mt-0.5 block text-xs leading-relaxed text-ink-500">Manager, Senior Manager and the MD.</span>
					</span>
				</label>
				<label
					class="flex cursor-pointer gap-3 rounded-xl border p-3.5 transition"
					:class="form.visibility === privateOption.value ? 'border-ink-800 bg-ink-50 ring-2 ring-ink-300' : 'border-ink-200 hover:border-ink-300'"
				>
					<input v-model="form.visibility" type="radio" name="visibility" :value="privateOption.value" class="sr-only" />
					<component :is="privateOption.icon" class="mt-0.5 h-5 w-5 shrink-0" :class="form.visibility === privateOption.value ? 'text-ink-900' : 'text-ink-400'" />
					<span>
						<span class="block text-[14px] font-medium text-ink-900">{{ privateOption.title }}</span>
						<span class="mt-0.5 block text-xs leading-relaxed text-ink-500">{{ privateOption.body }}</span>
					</span>
				</label>
			</div>
		</fieldset>

		<div
			class="fixed inset-x-0 bottom-0 z-30 flex items-center justify-end gap-3 border-t border-ink-200/70 bg-white/95 px-4 pt-3 pb-[calc(env(safe-area-inset-bottom)+0.75rem)] backdrop-blur-md lg:static lg:border-0 lg:bg-transparent lg:p-0"
		>
			<span v-if="attachments.busy.value || docsBusy" class="text-[13px] text-ink-500">Uploading…</span>
			<AppButton type="submit" size="lg" :loading="submitting" :disabled="attachments.busy.value || docsBusy" class="w-full sm:w-auto">
				<Lightbulb v-if="mode === 'idea'" class="h-4 w-4" />
				<Smartphone v-else-if="mode === 'app'" class="h-4 w-4" />
				{{ mode === "idea" ? "Share idea" : feature ? "Send feature request" : mode === "app" ? "Send app issue" : "Submit report" }}
			</AppButton>
		</div>
	</form>
</template>
