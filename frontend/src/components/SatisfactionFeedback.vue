<script setup lang="ts">
/**
 * Shown to the reporter when a solution is waiting. The rating never decides anything:
 * only "Solution Accepted" or "Solution Not OK – Reopen" does.
 */
import { CheckCircle2, Paperclip, RotateCcw } from "lucide-vue-next"
import { computed, ref } from "vue"

import { confirmSolution, reopenIssue } from "@/api/helpdesk"
import { useAttachments } from "@/composables/useAttachments"
import { SATISFACTION_FACES, SATISFACTION_LABELS } from "@/lib/engagement"
import { useSession } from "@/stores/session"
import { useToasts } from "@/stores/toast"

import AttachmentPicker from "./AttachmentPicker.vue"
import AppButton from "./ui/AppButton.vue"

const props = defineProps<{ issue: string; cycle: number }>()
const emit = defineEmits<{ done: [accepted: boolean] }>()
const session = useSession()
const toasts = useToasts()
const attachments = useAttachments(3)

const rating = ref(0)
const solved = ref<"" | "Yes" | "No" | "Partially">("")
const comments = ref("")
const showAttach = ref(false)
const busy = ref<"" | "ok" | "reopen">("")
const reasonError = ref("")
const uploading = computed(() => attachments.busy.value)

async function submit(accepted: boolean) {
	reasonError.value = ""
	if (!accepted && !comments.value.trim()) {
		reasonError.value = "Please tell the team what is still wrong."
		return
	}
	if (attachments.failed.value) {
		toasts.error("An attachment did not upload", "Retry or remove it first.")
		return
	}
	busy.value = accepted ? "ok" : "reopen"
	const payload = { rating: rating.value, problem_solved: solved.value, attachments: attachments.refs.value }
	try {
		if (accepted) {
			await confirmSolution(props.issue, { ...payload, feedback: comments.value.trim() })
			toasts.success("Thank you!", "The issue is marked as resolved.")
		} else {
			await reopenIssue(props.issue, comments.value.trim(), payload)
			toasts.success("Issue reopened", "The person handling it has been told.")
		}
		emit("done", accepted)
	} catch (e) {
		toasts.error("That didn't work", (e as Error).message)
	} finally {
		busy.value = ""
	}
}
</script>

<template>
	<section class="card overflow-hidden border-violet-200 animate-fade-up" aria-labelledby="fb-heading">
		<div class="border-b border-violet-100 bg-gradient-to-br from-violet-50 to-white px-5 py-4">
			<h2 id="fb-heading" class="text-[15px] font-semibold text-violet-950">A solution is ready — how did it go?</h2>
			<p class="mt-0.5 text-[13px] text-violet-900/70">Read the proposed solution below, then let the team know.<template v-if="cycle > 1"> (Round {{ cycle }})</template></p>
		</div>
		<div class="space-y-5 p-5">
			<fieldset>
				<legend class="mb-2 text-[14px] font-medium text-ink-800">How satisfied are you with the solution provided?</legend>
				<div class="grid grid-cols-5 gap-1.5" role="radiogroup" aria-label="Satisfaction">
					<button
						v-for="n in 5"
						:key="n"
						type="button"
						role="radio"
						:aria-checked="rating === n"
						:aria-label="`${n} – ${SATISFACTION_LABELS[n - 1]}`"
						class="flex h-14 flex-col items-center justify-center gap-1 rounded-xl border px-1 transition active:scale-95 sm:h-auto sm:py-2.5"
						:class="rating === n ? 'border-brand-500 bg-brand-50 ring-2 ring-brand-200' : 'border-ink-200 hover:border-ink-300'"
						@click="rating = rating === n ? 0 : n"
					>
						<span class="text-[26px] leading-none transition" :class="rating && rating !== n ? 'opacity-40 grayscale' : ''" aria-hidden="true">{{ SATISFACTION_FACES[n - 1] }}</span>
						<span class="hidden text-center text-xs font-medium leading-tight text-ink-600 sm:block" aria-hidden="true">{{ SATISFACTION_LABELS[n - 1] }}</span>
					</button>
				</div>
				<div class="mt-1.5 flex justify-between text-[11px] text-ink-500 sm:hidden" aria-hidden="true">
					<span>Very dissatisfied</span><span>Very satisfied</span>
				</div>
				<p class="mt-1 text-center text-[13px] font-medium sm:hidden" :class="rating ? 'text-brand-700' : 'text-ink-400'" aria-live="polite">
					{{ rating ? `${rating} · ${SATISFACTION_LABELS[rating - 1]}` : "Tap a face (optional)" }}
				</p>
			</fieldset>

			<fieldset>
				<legend class="mb-2 text-[14px] font-medium text-ink-800">Was your problem completely solved?</legend>
				<div class="grid grid-cols-3 gap-2">
					<label
						v-for="o in ['Yes', 'Partially', 'No'] as const"
						:key="o"
						class="flex h-11 cursor-pointer items-center justify-center rounded-xl border text-[14px] font-medium"
						:class="solved === o ? 'border-brand-500 bg-brand-50 text-brand-800' : 'border-ink-200 text-ink-700'"
					>
						<input v-model="solved" type="radio" :value="o" class="sr-only" />{{ o }}
					</label>
				</div>
			</fieldset>

			<div>
				<label :for="`fb-${issue}`" class="mb-1.5 block text-[14px] font-medium text-ink-800">Comments <span class="font-normal text-ink-400">(required if you reopen)</span></label>
				<textarea :id="`fb-${issue}`" v-model="comments" rows="3" maxlength="2000" class="input" placeholder="Anything the team should know?" :aria-invalid="!!reasonError" />
				<p v-if="reasonError" class="mt-1 text-xs text-red-600" role="alert">{{ reasonError }}</p>
			</div>

			<div>
				<button type="button" class="inline-flex items-center gap-1.5 text-[13px] font-medium text-ink-600 hover:text-ink-900" :aria-expanded="showAttach" @click="showAttach = !showAttach">
					<Paperclip class="h-4 w-4" /> Add a photo or voice note <span class="font-normal text-ink-400">(optional)</span>
				</button>
				<AttachmentPicker v-if="showAttach" class="mt-2" :attachments="attachments" :max-photos="3" :voice-max-seconds="session.boot?.limits?.voice_max_seconds ?? 120" compact />
			</div>

			<div class="grid gap-2 sm:grid-cols-2">
				<AppButton size="lg" :loading="busy === 'ok'" :disabled="!!busy || uploading" class="!bg-emerald-600 hover:!bg-emerald-700" @click="submit(true)">
					<CheckCircle2 class="h-5 w-5" /> Solution Accepted
				</AppButton>
				<AppButton size="lg" variant="secondary" :loading="busy === 'reopen'" :disabled="!!busy || uploading" @click="submit(false)">
					<RotateCcw class="h-5 w-5" /> Not OK – Reopen Issue
				</AppButton>
			</div>
		</div>
	</section>
</template>
