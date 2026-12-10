<script setup lang="ts">
import { AlertCircle, Camera, ImagePlus, Loader2, Music, RotateCcw, X } from "lucide-vue-next"
import { ref } from "vue"

import type { Attachments } from "@/composables/useAttachments"
import { useToasts } from "@/stores/toast"

import AudioPlayer from "./AudioPlayer.vue"
import CameraCapture from "./CameraCapture.vue"
import VoiceRecorder from "./VoiceRecorder.vue"

const props = withDefaults(
	defineProps<{
		attachments: Attachments
		maxPhotos: number
		voiceMaxSeconds?: number
		compact?: boolean
		/** also offer picking an audio file from the device (not only recording) */
		audioUpload?: boolean
	}>(),
	{ voiceMaxSeconds: 120 },
)
const toasts = useToasts()
const input = ref<HTMLInputElement | null>(null)
const cameraInput = ref<HTMLInputElement | null>(null)
const audioInput = ref<HTMLInputElement | null>(null)
const cameraOpen = ref(false)
const a = props.attachments

// Phones/tablets: <input capture> opens the native camera app. Desktops ignore `capture`,
// so they get an in-app webcam dialog instead (when a camera API exists).
const touch = typeof window !== "undefined" && window.matchMedia?.("(pointer: coarse)").matches
const hasCamera = touch || (typeof navigator !== "undefined" && !!navigator.mediaDevices?.getUserMedia)

function openCamera() {
	if (touch) cameraInput.value?.click()
	else cameraOpen.value = true
}

async function onCaptured(file: File) {
	const skipped = await a.addPhotos([file])
	if (skipped) toasts.push("info", skipped)
}

async function onAudio(e: Event) {
	const el = e.target as HTMLInputElement
	const file = el.files?.[0]
	el.value = ""
	if (!file) return
	const err = await a.addAudioFile(file, props.voiceMaxSeconds)
	if (err) toasts.error("Could not add audio", err)
}

async function onPick(e: Event) {
	const el = e.target as HTMLInputElement
	if (el.files?.length) {
		const skipped = await a.addPhotos(el.files)
		if (skipped) toasts.push("info", skipped)
	}
	el.value = ""
}
</script>

<template>
	<div class="space-y-3">
		<div class="flex flex-wrap gap-2 sm:gap-2.5">
			<div
				v-for="p in a.photos.value"
				:key="p.id"
				class="group relative h-[4.5rem] w-[4.5rem] overflow-hidden rounded-xl border border-ink-200 bg-ink-100 sm:h-24 sm:w-24"
			>
				<img :src="p.previewUrl" alt="Photo to attach" class="h-full w-full object-cover" />
				<div
					v-if="p.status !== 'done'"
					class="absolute inset-0 flex items-center justify-center"
					:class="p.status === 'error' ? 'bg-red-900/60' : 'bg-ink-900/40'"
				>
					<button
						v-if="p.status === 'error'"
						type="button"
						class="flex flex-col items-center text-[11px] font-medium text-white"
						:title="p.error"
						@click="a.retry(p.id)"
					>
						<RotateCcw class="mb-0.5 h-4 w-4" /> Retry
					</button>
					<span v-else class="text-[11px] font-semibold tabular-nums text-white">
						<Loader2 v-if="p.progress >= 1" class="h-4 w-4 animate-spin" />
						<template v-else>{{ Math.round(p.progress * 100) }}%</template>
					</span>
				</div>
				<button
					type="button"
					class="absolute right-1 top-1 rounded-full bg-ink-900/70 p-1 text-white opacity-100 transition sm:opacity-0 sm:group-hover:opacity-100"
					aria-label="Remove photo"
					@click="a.remove(p.id)"
				>
					<X class="h-3.5 w-3.5" />
				</button>
			</div>

			<button
				v-if="a.photoSlots.value > 0"
				type="button"
				class="flex h-[4.5rem] w-[4.5rem] flex-col items-center justify-center gap-1 rounded-xl border border-dashed border-ink-300 bg-white text-ink-500 transition hover:border-brand-400 hover:text-brand-600 sm:h-24 sm:w-24"
				@click="input?.click()"
			>
				<ImagePlus class="h-5 w-5" aria-hidden="true" />
				<span class="text-[11px] font-medium">{{ a.photos.value.length ? "Add more" : "Add photo" }}</span>
			</button>
			<button
				v-if="a.photoSlots.value > 0 && hasCamera"
				type="button"
				class="flex h-[4.5rem] w-[4.5rem] flex-col items-center justify-center gap-1 rounded-xl border border-dashed border-ink-300 bg-white text-ink-500 transition hover:border-brand-400 hover:text-brand-600 sm:h-24 sm:w-24"
				@click="openCamera"
			>
				<Camera class="h-5 w-5" aria-hidden="true" />
				<span class="text-[11px] font-medium">Take photo</span>
			</button>
			<!-- extra tiles from the parent (e.g. "Add PDF"), shown next to the photo buttons -->
			<slot name="tiles" />
			<input ref="input" type="file" accept="image/*" multiple class="hidden" @change="onPick" />
			<input ref="cameraInput" type="file" accept="image/*" capture="environment" class="hidden" @change="onPick" />
		</div>

		<div v-if="a.voice.value" class="space-y-1">
			<div class="flex items-center gap-2">
				<AudioPlayer
					class="flex-1"
					:src="a.voice.value.previewUrl"
					:known-duration="a.voice.value.duration"
					:dense="compact"
				/>
				<button
					type="button"
					class="rounded-lg p-2 text-ink-400 hover:bg-ink-100 hover:text-ink-700"
					aria-label="Remove voice note"
					@click="a.remove(a.voice.value.id)"
				>
					<X class="h-4 w-4" />
				</button>
			</div>
			<p v-if="a.voice.value.status === 'uploading'" class="text-xs text-ink-500">
				Uploading voice note… {{ Math.round(a.voice.value.progress * 100) }}%
			</p>
			<p v-else-if="a.voice.value.status === 'error'" class="flex items-center gap-1.5 text-xs text-red-600">
				<AlertCircle class="h-3.5 w-3.5" /> {{ a.voice.value.error }}
				<button type="button" class="font-medium underline" @click="a.retry(a.voice.value.id)">Retry</button>
			</p>
		</div>
		<template v-else-if="voiceMaxSeconds > 0">
			<VoiceRecorder
				:max-seconds="voiceMaxSeconds"
				:compact="compact"
				@recorded="(blob, duration, mime) => a.setVoice(blob, duration, mime)"
			/>
			<button
				v-if="audioUpload"
				type="button"
				class="inline-flex items-center gap-2 rounded-xl border border-dashed border-ink-300 px-3.5 py-2.5 text-[13px] font-medium text-ink-700 hover:bg-ink-50"
				@click="audioInput?.click()"
			>
				<Music class="h-4 w-4" /> Upload audio file
				<span class="font-normal text-ink-400">(MP3, M4A · up to {{ Math.round(voiceMaxSeconds / 60) }} min, 5 MB)</span>
			</button>
			<input
				v-if="audioUpload"
				ref="audioInput"
				type="file"
				accept="audio/mpeg,audio/mp4,audio/x-m4a,audio/aac,audio/ogg,audio/webm,.mp3,.m4a,.ogg,.webm"
				class="hidden"
				@change="onAudio"
			/>
		</template>
		<CameraCapture v-if="hasCamera && !touch" :open="cameraOpen" @close="cameraOpen = false" @captured="onCaptured" />
	</div>
</template>
