<script setup lang="ts">
/**
 * WhatsApp-style message bar: type a message, add photos (gallery or camera), or tap the mic to
 * record a voice note that is sent as soon as you tap send. Files upload while you type, so
 * sending only passes references.
 */
import { AlertCircle, Camera, ImagePlus, Loader2, Lock, Mic, RotateCcw, SendHorizontal, Trash2, X } from "lucide-vue-next"
import { computed, nextTick, ref, watch } from "vue"

import type { AttachmentRef } from "@/api/types"
import AudioPlayer from "@/components/AudioPlayer.vue"
import CameraCapture from "@/components/CameraCapture.vue"
import { useAttachments } from "@/composables/useAttachments"
import { useVoiceRecorder } from "@/composables/useVoiceRecorder"
import { clock } from "@/lib/format"
import { useToasts } from "@/stores/toast"

export interface ChatPayload {
	text: string
	attachments: AttachmentRef[]
	internal: boolean
}

const props = withDefaults(
	defineProps<{
		send: (p: ChatPayload) => Promise<unknown>
		maxPhotos?: number
		voiceMaxSeconds?: number
		allowInternal?: boolean
		/** only internal remarks can be posted (e.g. management on a closed issue) */
		forceInternal?: boolean
		placeholder?: string
	}>(),
	{ maxPhotos: 4, voiceMaxSeconds: 120, placeholder: "Message" },
)
const emit = defineEmits<{ sent: [] }>()

const toasts = useToasts()
const attachments = useAttachments(props.maxPhotos)
const rec = useVoiceRecorder(props.voiceMaxSeconds)
const text = ref("")
const internalChoice = ref(false)
const internal = computed(() => props.forceInternal || internalChoice.value)
const sending = ref(false)
const voiceQueued = ref(false)

const box = ref<HTMLTextAreaElement | null>(null)
const gallery = ref<HTMLInputElement | null>(null)
const cameraInput = ref<HTMLInputElement | null>(null)
const cameraOpen = ref(false)

const touch = typeof window !== "undefined" && !!window.matchMedia?.("(pointer: coarse)").matches
const hasCamera = touch || (typeof navigator !== "undefined" && !!navigator.mediaDevices?.getUserMedia)
const recording = computed(() => rec.state.value === "recording" || rec.state.value === "requesting")

const hasDraft = computed(() => !!text.value.trim() || attachments.items.value.length > 0)
const ready = computed(
	() =>
		(!!text.value.trim() || attachments.refs.value.length > 0) &&
		!attachments.busy.value &&
		!attachments.failed.value &&
		!sending.value,
)

function grow() {
	const el = box.value
	if (!el) return
	el.style.height = "auto"
	el.style.height = `${Math.min(el.scrollHeight, 144)}px`
}

async function submit() {
	if (!ready.value) return
	sending.value = true
	try {
		await props.send({ text: text.value.trim(), attachments: attachments.refs.value, internal: internal.value })
		text.value = ""
		internalChoice.value = false
		attachments.reset()
		await nextTick()
		grow()
		emit("sent")
	} catch (e) {
		toasts.error("Message not sent", (e as Error).message)
	} finally {
		sending.value = false
		voiceQueued.value = false
	}
}

function onKeydown(e: KeyboardEvent) {
	// desktop: Enter sends, Shift+Enter adds a line. Phones keep Enter for new lines.
	if (e.key === "Enter" && !e.shiftKey && !touch && !e.isComposing) {
		e.preventDefault()
		submit()
	}
}

// ------------------------------------------------------------------ photos
async function addPhotos(list: FileList | File[]) {
	const skipped = await attachments.addPhotos(list)
	if (skipped) toasts.push("info", skipped)
}
function onPick(e: Event) {
	const el = e.target as HTMLInputElement
	if (el.files?.length) addPhotos(el.files)
	el.value = ""
}
function openCamera() {
	if (touch) cameraInput.value?.click()
	else cameraOpen.value = true
}

// ------------------------------------------------------------------ voice
function stopAndSend() {
	voiceQueued.value = true
	rec.stop()
}
watch(rec.state, (state) => {
	if (state === "recorded" && rec.blob.value) {
		attachments.setVoice(rec.blob.value, rec.elapsed.value, rec.mimeType.value)
		rec.discard()
	} else if (state === "error" && rec.error.value) {
		toasts.error("Can't record", rec.error.value)
		rec.discard()
	}
})
// the voice note is sent as soon as its upload finishes
watch([() => attachments.busy.value, () => attachments.failed.value, voiceQueued], ([busy, failed, queued]) => {
	if (!queued || busy) return
	if (failed) {
		voiceQueued.value = false
		return
	}
	submit()
})

const BARS = 28
function bar(i: number) {
	const wave = 0.35 + 0.65 * Math.abs(Math.sin((i / BARS) * Math.PI * 2 + rec.elapsed.value * 6))
	return `${Math.max(14, rec.level.value * wave * 100)}%`
}
</script>

<template>
	<div class="sticky bottom-0 z-10 -mx-4 bg-gradient-to-t from-ink-50 via-ink-50/95 to-ink-50/0 px-2 pb-[calc(env(safe-area-inset-bottom)+0.5rem)] pt-3 sm:mx-0 sm:px-0">
		<!-- pending photos / voice note -->
		<div v-if="attachments.items.value.length" class="mb-2 flex flex-wrap items-center gap-2 rounded-2xl bg-white p-2 shadow-card ring-1 ring-ink-200">
			<div v-for="p in attachments.photos.value" :key="p.id" class="relative h-16 w-16 overflow-hidden rounded-xl bg-ink-100">
				<img :src="p.previewUrl" alt="Photo to send" class="h-full w-full object-cover" />
				<div v-if="p.status !== 'done'" class="absolute inset-0 flex items-center justify-center" :class="p.status === 'error' ? 'bg-red-900/60' : 'bg-ink-900/40'">
					<button v-if="p.status === 'error'" type="button" class="text-white" :title="p.error" aria-label="Retry upload" @click="attachments.retry(p.id)">
						<RotateCcw class="h-4 w-4" />
					</button>
					<span v-else class="text-[11px] font-semibold tabular-nums text-white">{{ Math.round(p.progress * 100) }}%</span>
				</div>
				<button type="button" class="absolute right-0.5 top-0.5 rounded-full bg-ink-900/70 p-0.5 text-white" aria-label="Remove photo" @click="attachments.remove(p.id)">
					<X class="h-3.5 w-3.5" />
				</button>
			</div>
			<div v-if="attachments.voice.value" class="flex min-w-[14rem] flex-1 items-center gap-2">
				<AudioPlayer class="flex-1" :src="attachments.voice.value.previewUrl" :known-duration="attachments.voice.value.duration" dense />
				<Loader2 v-if="attachments.voice.value.status === 'uploading'" class="h-4 w-4 animate-spin text-ink-400" aria-label="Uploading" />
				<button v-else-if="attachments.voice.value.status === 'error'" type="button" class="flex items-center gap-1 text-xs text-red-600" @click="attachments.retry(attachments.voice.value.id)">
					<AlertCircle class="h-3.5 w-3.5" /> Retry
				</button>
				<button type="button" class="rounded-lg p-1.5 text-ink-400 hover:bg-ink-100" aria-label="Remove voice note" @click="attachments.remove(attachments.voice.value.id)">
					<X class="h-4 w-4" />
				</button>
			</div>
		</div>

		<p v-if="forceInternal" class="mb-1.5 flex items-center gap-1.5 px-2 text-xs text-amber-800">
			<Lock class="h-3.5 w-3.5" /> This chat is closed. You can still leave internal remarks for management.
		</p>

		<!-- recording bar -->
		<div v-if="recording" class="flex h-12 items-center gap-2 rounded-full bg-white pl-1 pr-1 shadow-card ring-1 ring-red-200" role="status" aria-live="polite">
			<button type="button" class="flex h-10 w-10 items-center justify-center rounded-full text-ink-500 hover:bg-ink-100" aria-label="Discard recording" @click="rec.discard()">
				<Trash2 class="h-5 w-5" />
			</button>
			<span class="h-2.5 w-2.5 shrink-0 animate-pulse rounded-full bg-red-600" aria-hidden="true" />
			<span class="w-11 shrink-0 text-[14px] font-medium tabular-nums text-ink-800">{{ clock(rec.elapsed.value) }}</span>
			<div class="flex h-7 flex-1 items-center gap-[3px] overflow-hidden" aria-hidden="true">
				<span v-for="i in BARS" :key="i" class="w-[3px] flex-1 rounded-full bg-red-400/80 transition-[height] duration-75" :style="{ height: bar(i) }" />
			</div>
			<button
				type="button"
				class="flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-brand-600 text-white transition active:scale-95"
				aria-label="Send voice note"
				:disabled="rec.state.value !== 'recording'"
				@click="stopAndSend"
			>
				<SendHorizontal class="h-5 w-5" />
			</button>
		</div>

		<!-- message bar -->
		<div v-else class="flex items-end gap-1.5">
			<div
				class="flex min-w-0 flex-1 items-end rounded-[1.5rem] bg-white px-1 shadow-card ring-1 transition focus-within:ring-2"
				:class="internal ? 'ring-amber-300 focus-within:ring-amber-400' : 'ring-ink-200 focus-within:ring-brand-400'"
			>
				<button
					v-if="allowInternal && !forceInternal"
					type="button"
					class="mb-1 flex h-10 w-10 shrink-0 items-center justify-center rounded-full transition"
					:class="internalChoice ? 'bg-amber-100 text-amber-800' : 'text-ink-400 hover:bg-ink-100 hover:text-ink-700'"
					:aria-pressed="internalChoice"
					:title="internalChoice ? 'Internal remark: only management will see it' : 'Make this an internal remark'"
					aria-label="Internal remark"
					@click="internalChoice = !internalChoice"
				>
					<Lock class="h-[18px] w-[18px]" />
				</button>
				<button
					type="button"
					class="mb-1 flex h-10 w-10 shrink-0 items-center justify-center rounded-full text-ink-500 hover:bg-ink-100 hover:text-ink-800 disabled:opacity-40"
					aria-label="Add photos"
					:disabled="attachments.photoSlots.value <= 0"
					@click="gallery?.click()"
				>
					<ImagePlus class="h-5 w-5" />
				</button>
				<label class="sr-only" for="chat-box">{{ internal ? "Internal remark" : "Message" }}</label>
				<textarea
					id="chat-box"
					ref="box"
					v-model="text"
					rows="1"
					maxlength="5000"
					enterkeyhint="send"
					class="block max-h-36 min-h-[2.75rem] flex-1 resize-none border-0 bg-transparent px-1.5 py-[0.7rem] text-[15px] leading-snug text-ink-900 placeholder:text-ink-400 focus:outline-none focus:ring-0"
					:placeholder="internal ? 'Internal remark' : placeholder"
					@input="grow"
					@keydown="onKeydown"
				/>
				<button
					v-if="hasCamera && !text.trim()"
					type="button"
					class="mb-1 flex h-10 w-10 shrink-0 items-center justify-center rounded-full text-ink-500 hover:bg-ink-100 hover:text-ink-800 disabled:opacity-40"
					aria-label="Take a photo"
					:disabled="attachments.photoSlots.value <= 0"
					@click="openCamera"
				>
					<Camera class="h-5 w-5" />
				</button>
			</div>
			<button
				v-if="hasDraft"
				type="button"
				class="mb-0.5 flex h-11 w-11 shrink-0 items-center justify-center rounded-full bg-brand-600 text-white shadow-[0_6px_16px_-6px_rgba(37,99,235,.7)] transition active:scale-95 disabled:opacity-50"
				:disabled="!ready"
				aria-label="Send"
				@click="submit"
			>
				<Loader2 v-if="sending || attachments.busy.value" class="h-5 w-5 animate-spin" />
				<SendHorizontal v-else class="h-5 w-5" />
			</button>
			<button
				v-else
				type="button"
				class="mb-0.5 flex h-11 w-11 shrink-0 items-center justify-center rounded-full bg-brand-600 text-white shadow-[0_6px_16px_-6px_rgba(37,99,235,.7)] transition active:scale-95"
				aria-label="Record a voice note"
				@click="rec.start()"
			>
				<Mic class="h-5 w-5" />
			</button>
		</div>

		<input ref="gallery" type="file" accept="image/*" multiple class="hidden" @change="onPick" />
		<input ref="cameraInput" type="file" accept="image/*" capture="environment" class="hidden" @change="onPick" />
		<CameraCapture v-if="hasCamera && !touch" :open="cameraOpen" @close="cameraOpen = false" @captured="(f) => addPhotos([f])" />
	</div>
</template>
