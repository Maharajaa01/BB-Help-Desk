<script setup lang="ts">
import { CheckCircle2, FileText, Lightbulb, Loader2, ShieldCheck, Users, X } from "lucide-vue-next"
import { computed, reactive, ref } from "vue"
import { onBeforeRouteLeave, useRoute, useRouter } from "vue-router"

import { createSuggestion } from "@/api/engagement"
import type { SuggestionVisibility } from "@/api/engagement"
import { uploadAttachment } from "@/api/helpdesk"
import type { AttachmentRef } from "@/api/types"
import AttachmentPicker from "@/components/AttachmentPicker.vue"
import ProjectSelect from "@/components/ProjectSelect.vue"
import AppButton from "@/components/ui/AppButton.vue"
import { useAttachments } from "@/composables/useAttachments"
import { useConfirm } from "@/stores/confirm"
import { useSession } from "@/stores/session"
import { useToasts } from "@/stores/toast"

const session = useSession()
const router = useRouter()
const route = useRoute()
const toasts = useToasts()
const confirm = useConfirm()
const attachments = useAttachments(4)
const MAX_DOCS = 5

// PDFs (uploaded straight away, like photos; claimed when the idea is submitted)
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

const form = reactive({
	title: "",
	description: "",
	visibility: "All Staff" as SuggestionVisibility,
	// optional; preset when sharing from a project's page
	project: typeof route.query.project === "string" ? route.query.project : "",
})
const errors = reactive({ title: "", description: "" })
const submitting = ref(false)
const done = ref<string | null>(null)
const dirty = computed(() => !!(form.title || form.description || attachments.items.value.length || docs.value.length))

const VIS = [
	{ value: "All Staff" as const, icon: Users, title: "All staff", body: "Everyone can see it with your name." },
	{ value: "Management Only" as const, icon: ShieldCheck, title: "Management only", body: "Only management can see it." },
]

async function submit() {
	errors.title = form.title.trim() ? "" : "Give your idea a short title."
	errors.description = form.description.trim() ? "" : "Describe your idea and how it would help."
	if (errors.title || errors.description) return
	if (attachments.busy.value || docsBusy.value) return
	if (attachments.failed.value || docs.value.some((d) => d.error)) {
		toasts.error("Some attachments did not upload", "Retry or remove them, then submit again.")
		return
	}
	submitting.value = true
	try {
		const res = await createSuggestion({
			title: form.title.trim(),
			description: form.description.trim(),
			visibility: form.visibility,
			project: form.project || null,
			attachments: [...attachments.refs.value, ...docs.value.filter((d) => d.ref).map((d) => d.ref!)],
		})
		done.value = res.name
		window.scrollTo({ top: 0 })
	} catch (e) {
		toasts.error("Could not share your idea", (e as Error).message)
	} finally {
		submitting.value = false
	}
}

onBeforeRouteLeave(async () => {
	if (done.value || !dirty.value) return true
	return confirm.ask({ title: "Discard this idea?", confirmLabel: "Discard", cancelLabel: "Keep editing", tone: "danger" })
})
</script>

<template>
	<div v-if="done" class="mx-auto max-w-lg py-6 sm:py-12">
		<div class="card animate-fade-up px-6 py-10 text-center">
			<span class="mx-auto flex h-16 w-16 items-center justify-center rounded-full bg-amber-50 text-amber-500"><Lightbulb class="h-8 w-8" /></span>
			<h1 class="mt-5 text-xl font-semibold text-ink-900">Thanks for sharing your idea!</h1>
			<p class="mt-2 text-[14px] text-ink-600">
				<template v-if="form.visibility === 'Management Only'">The management team will review it.</template>
				<template v-else>Your colleagues can see it, and management will review it.</template>
			</p>
			<div class="mt-6 flex flex-col gap-2 sm:flex-row sm:justify-center">
				<AppButton @click="router.replace({ name: 'suggestion', params: { name: done } })"><CheckCircle2 class="h-4 w-4" /> View my idea</AppButton>
				<AppButton variant="secondary" @click="router.replace({ name: 'suggestions' })">See all ideas</AppButton>
			</div>
		</div>
	</div>

	<form v-else class="mx-auto max-w-2xl space-y-4 pb-24 lg:pb-0" novalidate @submit.prevent="submit">
		<h1 class="page-title hidden lg:block">Share an idea</h1>
		<div class="card space-y-4 p-5 sm:p-6">
			<div>
				<label for="s-title" class="label">Suggestion title</label>
				<input id="s-title" v-model="form.title" maxlength="140" class="input" placeholder="e.g. A quiet corner for teachers to prepare" :aria-invalid="!!errors.title" />
				<p v-if="errors.title" class="mt-1 text-xs text-red-600">{{ errors.title }}</p>
			</div>
			<div>
				<label for="s-desc" class="label">Your idea</label>
				<textarea id="s-desc" v-model="form.description" rows="5" maxlength="5000" class="input" placeholder="What would you change, and how would it help students or staff?" :aria-invalid="!!errors.description" />
				<p v-if="errors.description" class="mt-1 text-xs text-red-600">{{ errors.description }}</p>
			</div>
			<ProjectSelect id="idea-project" v-model="form.project" />
			<div>
				<span class="label">Photos, PDFs or a voice note <span class="font-normal text-ink-400">(optional)</span></span>
				<AttachmentPicker :attachments="attachments" :max-photos="4" :voice-max-seconds="session.boot?.limits?.voice_max_seconds ?? 120">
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

		<fieldset class="card p-5 sm:p-6">
			<legend class="sr-only">Who can see this?</legend>
			<p class="label">Who can see this?</p>
			<div class="grid gap-2 sm:grid-cols-2">
				<label
					v-for="v in VIS"
					:key="v.value"
					class="flex cursor-pointer gap-3 rounded-xl border p-3.5 transition sm:flex-col sm:gap-2"
					:class="form.visibility === v.value ? 'border-brand-300 bg-brand-50/50 ring-2 ring-brand-200' : 'border-ink-200 hover:border-ink-300'"
				>
					<input v-model="form.visibility" type="radio" name="visibility" :value="v.value" class="sr-only" />
					<component :is="v.icon" class="mt-0.5 h-5 w-5 shrink-0" :class="form.visibility === v.value ? 'text-brand-600' : 'text-ink-400'" />
					<span>
						<span class="block text-[14px] font-medium text-ink-900">{{ v.title }}</span>
						<span class="mt-0.5 block text-xs leading-relaxed text-ink-500">{{ v.body }}</span>
					</span>
				</label>
			</div>
		</fieldset>

		<div
			class="fixed inset-x-0 bottom-0 z-30 flex items-center justify-end gap-3 border-t border-ink-200/70 bg-white/95 px-4 pt-3 pb-[calc(env(safe-area-inset-bottom)+0.75rem)] backdrop-blur-md lg:static lg:border-0 lg:bg-transparent lg:p-0"
		>
			<span v-if="attachments.busy.value || docsBusy" class="text-[13px] text-ink-500">Uploading…</span>
			<AppButton type="submit" size="lg" :loading="submitting" :disabled="attachments.busy.value || docsBusy" class="w-full sm:w-auto">
				<Lightbulb class="h-4 w-4" /> Share idea
			</AppButton>
		</div>
	</form>
</template>
