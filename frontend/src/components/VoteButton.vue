<script setup lang="ts">
/** "Support" toggle. The server decides whether voting is allowed and returns the true count. */
import { ThumbsUp } from "lucide-vue-next"
import { ref } from "vue"

import { voteSuggestion } from "@/api/engagement"
import { useToasts } from "@/stores/toast"

const props = defineProps<{ name: string; voted: boolean; count: number; canVote: boolean; reason?: string | null; large?: boolean }>()
const emit = defineEmits<{ change: [{ voted: boolean; vote_count: number }] }>()
const toasts = useToasts()
const busy = ref(false)
const pop = ref(false)

async function toggle() {
	if (busy.value) return
	if (!props.canVote && !props.voted) {
		toasts.push("info", props.reason || "Voting is closed for this suggestion.")
		return
	}
	busy.value = true
	try {
		const res = await voteSuggestion(props.name, !props.voted)
		emit("change", res)
		if (res.voted) {
			pop.value = true
			window.setTimeout(() => (pop.value = false), 400)
		}
	} catch (e) {
		toasts.error("Couldn't update your vote", (e as Error).message)
	} finally {
		busy.value = false
	}
}
</script>

<template>
	<button
		type="button"
		class="inline-flex shrink-0 select-none items-center justify-center gap-1.5 rounded-xl border font-semibold tabular-nums transition active:scale-95 disabled:opacity-60"
		:class="[
			large ? 'h-12 min-w-[7.5rem] px-4 text-[15px]' : 'h-10 min-w-[4.25rem] px-3 text-[14px]',
			voted ? 'border-brand-600 bg-brand-600 text-white shadow-sm' : canVote ? 'border-ink-200 bg-white text-ink-700 hover:border-brand-300 hover:text-brand-700' : 'border-ink-200 bg-ink-50 text-ink-400',
		]"
		:aria-pressed="voted"
		:aria-label="voted ? `Remove your support (${count} supporters)` : `Support this idea (${count} supporters)`"
		:disabled="busy"
		@click.prevent.stop="toggle"
	>
		<ThumbsUp class="h-4 w-4 transition-transform" :class="[pop && 'scale-125', voted && 'fill-white/30']" />
		{{ count }}<span v-if="large" class="font-medium">{{ voted ? " Supported" : " Support" }}</span>
	</button>
</template>
