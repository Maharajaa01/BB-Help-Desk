<script setup lang="ts">
import { Pause, Play } from "lucide-vue-next"
import { computed, onBeforeUnmount, ref } from "vue"

import { clock } from "@/lib/format"

/**
 * Small voice-note player. `knownDuration` is the length measured while recording: Chrome
 * reports Infinity for MediaRecorder WebM files until they have been played through.
 */
const props = defineProps<{ src: string; knownDuration?: number | null; dense?: boolean }>()

const audio = ref<HTMLAudioElement | null>(null)
const playing = ref(false)
const current = ref(0)
const mediaDuration = ref(0)
const failed = ref(false)

const total = computed(() =>
	Number.isFinite(mediaDuration.value) && mediaDuration.value > 0 ? mediaDuration.value : props.knownDuration || 0,
)
const pct = computed(() => (total.value ? Math.min(100, (current.value / total.value) * 100) : 0))

function toggle() {
	const el = audio.value
	if (!el) return
	if (el.paused) {
		document.querySelectorAll<HTMLAudioElement>("audio[data-bbhd]").forEach((a) => a !== el && a.pause())
		el.play().catch(() => (failed.value = true))
	} else el.pause()
}

function seek(e: MouseEvent | KeyboardEvent) {
	const el = audio.value
	if (!el || !total.value) return
	if (e instanceof KeyboardEvent) {
		const step = e.key === "ArrowRight" ? 5 : e.key === "ArrowLeft" ? -5 : 0
		if (!step) return
		el.currentTime = Math.max(0, Math.min(total.value, el.currentTime + step))
		return
	}
	const rect = (e.currentTarget as HTMLElement).getBoundingClientRect()
	el.currentTime = ((e.clientX - rect.left) / rect.width) * total.value
}

onBeforeUnmount(() => audio.value?.pause())
</script>

<template>
	<div
		class="flex items-center gap-3 rounded-xl border border-ink-200 bg-white"
		:class="dense ? 'px-2 py-1.5' : 'px-3 py-2.5'"
	>
		<audio
			ref="audio"
			data-bbhd
			:src="src"
			preload="metadata"
			class="hidden"
			@play="playing = true"
			@pause="playing = false"
			@ended="playing = false; current = 0"
			@timeupdate="current = audio?.currentTime || 0"
			@loadedmetadata="mediaDuration = audio?.duration || 0"
			@durationchange="mediaDuration = audio?.duration || 0"
			@error="failed = true"
		/>
		<button
			type="button"
			class="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-brand-600 text-white transition hover:bg-brand-700 disabled:bg-ink-300"
			:disabled="failed"
			:aria-label="playing ? 'Pause voice note' : 'Play voice note'"
			@click="toggle"
		>
			<Pause v-if="playing" class="h-4 w-4" />
			<Play v-else class="ml-0.5 h-4 w-4" />
		</button>
		<div class="min-w-0 flex-1">
			<div
				class="group relative h-1.5 cursor-pointer rounded-full bg-ink-100"
				role="slider"
				tabindex="0"
				aria-label="Seek"
				:aria-valuenow="Math.round(current)"
				aria-valuemin="0"
				:aria-valuemax="Math.round(total)"
				@click="seek"
				@keydown="seek"
			>
				<div class="absolute inset-y-0 left-0 rounded-full bg-brand-500" :style="{ width: pct + '%' }" />
			</div>
			<p v-if="failed" class="mt-1 text-xs text-red-600">This voice note cannot be played in this browser.</p>
		</div>
		<span class="shrink-0 text-xs tabular-nums text-ink-500">
			{{ playing || current ? clock(current) : clock(total) }}
		</span>
	</div>
</template>
