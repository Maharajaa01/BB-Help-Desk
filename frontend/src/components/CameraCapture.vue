<script setup lang="ts">
import { Camera, Loader2, RefreshCw, SwitchCamera } from "lucide-vue-next"
import { onBeforeUnmount, ref, watch } from "vue"

import ModalDialog from "./ui/ModalDialog.vue"

/**
 * In-app camera for devices without a native camera picker (laptops/desktops with a webcam).
 * Phones use <input capture> instead, which opens the full camera app.
 */
const props = defineProps<{ open: boolean }>()
const emit = defineEmits<{ close: []; captured: [file: File] }>()

const video = ref<HTMLVideoElement | null>(null)
const state = ref<"starting" | "live" | "error">("starting")
const error = ref("")
const facing = ref<"user" | "environment">("environment")
const canSwitch = ref(false)
let stream: MediaStream | null = null

function stop() {
	stream?.getTracks().forEach((t) => t.stop())
	stream = null
}

function cameraError(e: unknown): string {
	const name = (e as DOMException)?.name
	if (name === "NotAllowedError" || name === "SecurityError")
		return "Camera access is blocked. Allow it in your browser settings and try again."
	if (name === "NotFoundError" || name === "OverconstrainedError") return "No camera was found on this device."
	if (name === "NotReadableError") return "The camera is being used by another app."
	return "The camera could not be started."
}

async function start() {
	stop()
	state.value = "starting"
	error.value = ""
	try {
		stream = await navigator.mediaDevices.getUserMedia({
			video: { facingMode: facing.value, width: { ideal: 1920 }, height: { ideal: 1080 } },
			audio: false,
		})
		if (!props.open) return stop()
		if (video.value) {
			video.value.srcObject = stream
			await video.value.play().catch(() => {})
		}
		const devices = await navigator.mediaDevices.enumerateDevices()
		canSwitch.value = devices.filter((d) => d.kind === "videoinput").length > 1
		state.value = "live"
	} catch (e) {
		stop()
		state.value = "error"
		error.value = cameraError(e)
	}
}

function flip() {
	facing.value = facing.value === "user" ? "environment" : "user"
	start()
}

function snap() {
	const v = video.value
	if (!v || !v.videoWidth) return
	const canvas = document.createElement("canvas")
	canvas.width = v.videoWidth
	canvas.height = v.videoHeight
	canvas.getContext("2d")?.drawImage(v, 0, 0)
	canvas.toBlob(
		(blob) => {
			if (!blob) return
			emit("captured", new File([blob], `camera-${Date.now()}.jpg`, { type: "image/jpeg" }))
			emit("close")
		},
		"image/jpeg",
		0.9,
	)
}

watch(
	() => props.open,
	(open) => (open ? start() : stop()),
)
onBeforeUnmount(stop)
</script>

<template>
	<ModalDialog :open="open" title="Take a photo" size="lg" dark @close="emit('close')">
		<div class="flex flex-col items-center gap-4 p-3 pt-14 sm:p-4 sm:pt-14">
			<div class="relative flex aspect-video w-full items-center justify-center overflow-hidden rounded-2xl bg-black">
				<video ref="video" class="h-full w-full object-contain" :class="facing === 'user' && '-scale-x-100'" playsinline muted />
				<Loader2 v-if="state === 'starting'" class="absolute h-8 w-8 animate-spin text-white/70" />
				<div v-if="state === 'error'" class="absolute inset-0 flex flex-col items-center justify-center gap-3 p-6 text-center text-white">
					<p class="text-[14px]">{{ error }}</p>
					<button type="button" class="inline-flex items-center gap-1.5 rounded-lg bg-white/15 px-3 py-2 text-[13px] font-medium hover:bg-white/25" @click="start">
						<RefreshCw class="h-4 w-4" /> Try again
					</button>
				</div>
			</div>
			<div class="flex w-full items-center justify-center gap-6 pb-2">
				<span class="h-11 w-11" />
				<button
					type="button"
					class="flex h-16 w-16 items-center justify-center rounded-full border-4 border-white bg-white/20 text-white transition hover:bg-white/30 disabled:opacity-40"
					:disabled="state !== 'live'"
					aria-label="Take photo"
					@click="snap"
				>
					<Camera class="h-6 w-6" />
				</button>
				<button
					v-if="canSwitch"
					type="button"
					class="flex h-11 w-11 items-center justify-center rounded-full bg-white/10 text-white hover:bg-white/20"
					aria-label="Switch camera"
					@click="flip"
				>
					<SwitchCamera class="h-5 w-5" />
				</button>
				<span v-else class="h-11 w-11" />
			</div>
		</div>
	</ModalDialog>
</template>
