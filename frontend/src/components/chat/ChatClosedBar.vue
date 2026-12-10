<script setup lang="ts">
/** Bottom bar of a closed chat: who closed it, and a Reopen button for the person who raised it. */
import { CheckCircle2, RotateCcw } from "lucide-vue-next"
import { ref } from "vue"

import AppButton from "@/components/ui/AppButton.vue"
import BottomSheet from "@/components/ui/BottomSheet.vue"
import { useToasts } from "@/stores/toast"

const props = defineProps<{
	text: string
	/** shown when the viewer may reopen; resolves once reopened */
	reopen?: (reason: string) => Promise<unknown>
	what?: string
}>()
const emit = defineEmits<{ reopened: [] }>()

const toasts = useToasts()
const sheet = ref(false)
const reason = ref("")
const busy = ref(false)

async function submit() {
	if (!props.reopen || !reason.value.trim()) return
	busy.value = true
	try {
		await props.reopen(reason.value.trim())
		sheet.value = false
		reason.value = ""
		toasts.success("Reopened", "The team has been told.")
		emit("reopened")
	} catch (e) {
		toasts.error("Could not reopen", (e as Error).message)
	} finally {
		busy.value = false
	}
}
</script>

<template>
	<div class="sticky bottom-0 z-10 -mx-4 bg-gradient-to-t from-ink-50 via-ink-50/95 to-ink-50/0 px-2 pb-[calc(env(safe-area-inset-bottom)+0.5rem)] pt-3 sm:mx-0 sm:px-0">
		<slot />
		<div class="flex items-center gap-3 rounded-2xl bg-white p-3 pl-4 shadow-card ring-1 ring-ink-200">
			<CheckCircle2 class="h-5 w-5 shrink-0 text-emerald-600" />
			<p class="min-w-0 flex-1 text-[13px] text-ink-600">{{ text }}</p>
			<AppButton v-if="reopen" size="sm" variant="secondary" @click="sheet = true"><RotateCcw class="h-4 w-4" /> Reopen</AppButton>
		</div>
		<slot name="after" />

		<BottomSheet :open="sheet" :title="`Reopen this ${what || 'issue'}?`" @close="sheet = false">
			<form class="space-y-3" @submit.prevent="submit">
				<textarea
					v-model="reason"
					rows="4"
					maxlength="2000"
					class="input"
					placeholder="Tell the team what is still not right…"
					aria-label="Reason"
				/>
				<AppButton type="submit" block size="lg" :loading="busy" :disabled="!reason.trim()">
					<RotateCcw class="h-4 w-4" /> Reopen
				</AppButton>
			</form>
		</BottomSheet>
	</div>
</template>
