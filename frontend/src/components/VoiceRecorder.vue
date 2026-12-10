<script setup lang="ts">
import { Mic, Square, X } from "lucide-vue-next"
import { computed, watch } from "vue"

import { useVoiceRecorder } from "@/composables/useVoiceRecorder"
import { clock } from "@/lib/format"

const props = withDefaults(defineProps<{ maxSeconds?: number; compact?: boolean }>(), { maxSeconds: 120 })
const emit = defineEmits<{ recorded: [blob: Blob, duration: number, mimeType: string] }>()

const rec = useVoiceRecorder(props.maxSeconds)
const progress = computed(() => (rec.elapsed.value / props.maxSeconds) * 100)
const nearLimit = computed(() => rec.remaining.value <= 15)
const BARS = 24

watch(rec.state, (state) => {
	if (state === "recorded" && rec.blob.value) {
		emit("recorded", rec.blob.value, rec.elapsed.value, rec.mimeType.value)
		rec.discard()
	}
})

function barHeight(i: number) {
	// a gentle wave scaled by the live input level
	const wave = 0.35 + 0.65 * Math.abs(Math.sin((i / BARS) * Math.PI * 2 + rec.elapsed.value * 6))
	return `${Math.max(12, rec.level.value * wave * 100)}%`
}
</script>

<template>
	<div>
		<button
			v-if="rec.state.value !== 'recording'"
			type="button"
			class="flex w-full items-center gap-3 rounded-xl border border-dashed border-ink-300 bg-white text-left transition hover:border-brand-400 hover:bg-brand-50/40 disabled:opacity-60"
			:class="compact ? 'px-3 py-2' : 'px-4 py-3'"
			:disabled="rec.state.value === 'requesting'"
			@click="rec.start()"
		>
			<span class="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-red-50 text-red-600">
				<Mic class="h-[18px] w-[18px]" aria-hidden="true" />
			</span>
			<span class="min-w-0">
				<span class="block text-[14px] font-medium text-ink-800">
					{{ rec.state.value === "requesting" ? "Waiting for microphone…" : "Record a voice note" }}
				</span>
				<span v-if="!compact" class="block text-xs text-ink-500">Up to {{ maxSeconds / 60 }} minutes. Speak in any language.</span>
			</span>
		</button>

		<div v-else class="rounded-xl border border-red-200 bg-red-50/50 p-3" role="status" aria-live="polite">
			<div class="flex items-center gap-3">
				<span class="relative flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-red-600 animate-pulse-ring">
					<Mic class="h-[18px] w-[18px] text-white" aria-hidden="true" />
				</span>
				<div class="flex h-8 flex-1 items-center gap-[3px] overflow-hidden" aria-hidden="true">
					<span
						v-for="i in BARS"
						:key="i"
						class="w-[3px] flex-1 rounded-full bg-red-400/80 transition-[height] duration-75"
						:style="{ height: barHeight(i) }"
					/>
				</div>
				<span class="shrink-0 text-[13px] font-medium tabular-nums" :class="nearLimit ? 'text-red-700' : 'text-ink-700'">
					{{ clock(rec.elapsed.value) }} / {{ clock(maxSeconds) }}
				</span>
			</div>
			<div class="mt-2.5 h-1 overflow-hidden rounded-full bg-red-100">
				<div class="h-full bg-red-500 transition-[width] duration-200" :style="{ width: progress + '%' }" />
			</div>
			<div class="mt-3 flex items-center justify-between">
				<span class="text-xs text-ink-500">{{ nearLimit ? `${Math.ceil(rec.remaining.value)}s left` : "Recording…" }}</span>
				<div class="flex gap-2">
					<button
						type="button"
						class="inline-flex h-8 items-center gap-1.5 rounded-lg px-3 text-[13px] font-medium text-ink-600 hover:bg-white"
						@click="rec.discard()"
					>
						<X class="h-4 w-4" /> Cancel
					</button>
					<button
						type="button"
						class="inline-flex h-8 items-center gap-1.5 rounded-lg bg-ink-900 px-3 text-[13px] font-medium text-white hover:bg-ink-800"
						@click="rec.stop()"
					>
						<Square class="h-3.5 w-3.5 fill-current" /> Stop
					</button>
				</div>
			</div>
		</div>

		<p v-if="rec.error.value" class="mt-2 text-[13px] text-red-600" role="alert">{{ rec.error.value }}</p>
	</div>
</template>
