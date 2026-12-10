import { computed, onBeforeUnmount, ref, shallowRef } from "vue"

export type RecorderState = "idle" | "requesting" | "recording" | "recorded" | "error"

const MIME_CANDIDATES = ["audio/webm;codecs=opus", "audio/webm", "audio/mp4", "audio/ogg;codecs=opus", "audio/mpeg"]

export function pickMimeType(): string | undefined {
	if (typeof MediaRecorder === "undefined" || typeof MediaRecorder.isTypeSupported !== "function") return undefined
	return MIME_CANDIDATES.find((t) => MediaRecorder.isTypeSupported(t))
}

export function extensionFor(mime: string): string {
	if (mime.includes("webm")) return "webm"
	if (mime.includes("mp4") || mime.includes("aac")) return "m4a"
	if (mime.includes("ogg")) return "ogg"
	if (mime.includes("mpeg")) return "mp3"
	return "webm"
}

function micError(e: unknown): string {
	const name = (e as DOMException)?.name
	if (name === "NotAllowedError" || name === "SecurityError")
		return "Microphone access is blocked. Allow it in your browser settings and try again."
	if (name === "NotFoundError" || name === "OverconstrainedError") return "No microphone was found on this device."
	if (name === "NotReadableError") return "The microphone is being used by another app."
	return "Could not start recording. Please try again."
}

/**
 * MediaRecorder wrapper with a hard maximum length.
 * Recording stops by itself at `maxSeconds`; `level` (0..1) drives the live meter.
 */
export function useVoiceRecorder(maxSeconds = 120) {
	const state = ref<RecorderState>("idle")
	const elapsed = ref(0)
	const level = ref(0)
	const error = ref("")
	const blob = shallowRef<Blob | null>(null)
	const url = ref("")
	const mimeType = ref("")

	const secure = typeof window === "undefined" || window.isSecureContext
	const supported =
		typeof navigator !== "undefined" && !!navigator.mediaDevices?.getUserMedia && typeof MediaRecorder !== "undefined"

	let recorder: MediaRecorder | null = null
	let stream: MediaStream | null = null
	let audioCtx: AudioContext | null = null
	let analyser: AnalyserNode | null = null
	let chunks: Blob[] = []
	let startedAt = 0
	let raf = 0

	const remaining = computed(() => Math.max(0, maxSeconds - elapsed.value))

	function tick() {
		elapsed.value = Math.min(maxSeconds, (performance.now() - startedAt) / 1000)
		if (analyser) {
			const data = new Uint8Array(analyser.fftSize)
			analyser.getByteTimeDomainData(data)
			let sum = 0
			for (const v of data) sum += ((v - 128) / 128) ** 2
			level.value = Math.min(1, Math.sqrt(sum / data.length) * 3)
		}
		if (elapsed.value >= maxSeconds) {
			stop()
			return
		}
		raf = requestAnimationFrame(tick)
	}

	function releaseDevices() {
		cancelAnimationFrame(raf)
		stream?.getTracks().forEach((t) => t.stop())
		stream = null
		audioCtx?.close().catch(() => undefined)
		audioCtx = null
		analyser = null
		level.value = 0
	}

	async function start() {
		if (!secure) {
			state.value = "error"
			error.value = "Voice recording needs a secure (https) connection."
			return
		}
		if (!supported) {
			state.value = "error"
			error.value = "Voice recording is not supported in this browser."
			return
		}
		discard()
		state.value = "requesting"
		error.value = ""
		try {
			stream = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true } })
		} catch (e) {
			state.value = "error"
			error.value = micError(e)
			return
		}

		const mime = pickMimeType()
		recorder = mime ? new MediaRecorder(stream, { mimeType: mime, audioBitsPerSecond: 48000 }) : new MediaRecorder(stream)
		mimeType.value = recorder.mimeType || mime || "audio/webm"
		chunks = []
		recorder.ondataavailable = (e) => {
			if (e.data.size) chunks.push(e.data)
		}
		recorder.onstop = () => {
			releaseDevices()
			blob.value = new Blob(chunks, { type: mimeType.value })
			url.value = URL.createObjectURL(blob.value)
			state.value = blob.value.size ? "recorded" : "idle"
		}

		try {
			const Ctx = window.AudioContext || (window as unknown as { webkitAudioContext: typeof AudioContext }).webkitAudioContext
			audioCtx = new Ctx()
			analyser = audioCtx.createAnalyser()
			analyser.fftSize = 512
			audioCtx.createMediaStreamSource(stream).connect(analyser)
		} catch {
			analyser = null // the meter is decorative; recording still works
		}

		recorder.start(1000)
		startedAt = performance.now()
		elapsed.value = 0
		state.value = "recording"
		raf = requestAnimationFrame(tick)
	}

	function stop() {
		cancelAnimationFrame(raf)
		if (recorder && recorder.state !== "inactive") recorder.stop()
	}

	function discard() {
		if (recorder && recorder.state !== "inactive") {
			recorder.onstop = null
			recorder.stop()
		}
		releaseDevices()
		recorder = null
		if (url.value) URL.revokeObjectURL(url.value)
		url.value = ""
		blob.value = null
		elapsed.value = 0
		state.value = "idle"
		error.value = ""
	}

	onBeforeUnmount(discard)

	return { state, elapsed, remaining, level, error, blob, url, mimeType, supported, start, stop, discard, maxSeconds }
}
