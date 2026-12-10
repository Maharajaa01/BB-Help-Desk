import { computed, onBeforeUnmount, ref } from "vue"

import { uploadAttachment } from "@/api/helpdesk"
import type { AttachmentKind, AttachmentRef } from "@/api/types"
import { compressImage } from "@/lib/image"

import { extensionFor } from "./useVoiceRecorder"

export interface PendingAttachment {
	id: number
	kind: AttachmentKind
	previewUrl: string
	blob: Blob
	fileName: string
	duration?: number
	progress: number
	status: "uploading" | "done" | "error"
	error?: string
	file?: string // staged File name returned by the server
	abort?: () => void
}

let seq = 0
const MAX_ORIGINAL_BYTES = 30 * 1024 * 1024
const MAX_AUDIO_BYTES = 5 * 1024 * 1024 // matches services/files.py MAX_BYTES[VOICE]

function audioDuration(file: Blob): Promise<number | null> {
	return new Promise((resolve) => {
		const url = URL.createObjectURL(file)
		const el = new Audio()
		const done = (v: number | null) => {
			URL.revokeObjectURL(url)
			resolve(v)
		}
		el.preload = "metadata"
		// some WebM files report Infinity; the 5 MB cap still bounds them
		el.onloadedmetadata = () => done(Number.isFinite(el.duration) ? el.duration : 0)
		el.onerror = () => done(null)
		el.src = url
	})
}

/**
 * Photos and one voice note for a form. Each file uploads as soon as it is added, so the
 * final submit only sends references and is fast even on slow connections.
 */
export function useAttachments(maxPhotos: number) {
	const items = ref<PendingAttachment[]>([])

	const photos = computed(() => items.value.filter((i) => i.kind === "Photo"))
	const voice = computed(() => items.value.find((i) => i.kind === "Voice") ?? null)
	const busy = computed(() => items.value.some((i) => i.status === "uploading"))
	const failed = computed(() => items.value.some((i) => i.status === "error"))
	const photoSlots = computed(() => Math.max(0, maxPhotos - photos.value.length))
	const refs = computed<AttachmentRef[]>(() =>
		items.value
			.filter((i) => i.status === "done" && i.file)
			.map((i) => (i.kind === "Voice" ? { file: i.file!, duration: i.duration } : { file: i.file! })),
	)

	function find(id: number) {
		return items.value.find((i) => i.id === id)
	}

	function startUpload(id: number) {
		const item = find(id)
		if (!item) return
		item.status = "uploading"
		item.progress = 0
		item.error = undefined
		const { promise, abort } = uploadAttachment(item.blob, item.fileName, item.kind, (f) => {
			const current = find(id)
			if (current) current.progress = f
		})
		item.abort = abort
		promise
			.then((res) => {
				const current = find(id)
				if (!current) return
				current.file = res.file
				current.status = "done"
				current.progress = 1
			})
			.catch((e: Error) => {
				const current = find(id)
				if (!current) return
				current.status = "error"
				current.error = e.message
			})
	}

	/** Returns a message for files that were skipped, or "" */
	async function addPhotos(fileList: FileList | File[]): Promise<string> {
		const files = Array.from(fileList)
		let skipped = ""
		for (const file of files) {
			if (photoSlots.value <= 0) {
				skipped = `You can add up to ${maxPhotos} photos.`
				break
			}
			if (!file.type.startsWith("image/")) {
				skipped = "Only photos can be added here."
				continue
			}
			if (file.size > MAX_ORIGINAL_BYTES) {
				skipped = "One photo was too large to add."
				continue
			}
			const blob = await compressImage(file)
			const id = ++seq
			items.value.push({
				id,
				kind: "Photo",
				blob,
				fileName: blob.type === "image/jpeg" ? "photo.jpg" : file.name,
				previewUrl: URL.createObjectURL(blob),
				progress: 0,
				status: "uploading",
			})
			startUpload(id)
		}
		return skipped
	}

	function setVoice(blob: Blob, duration: number, mimeType: string) {
		if (voice.value) remove(voice.value.id)
		const id = ++seq
		items.value.push({
			id,
			kind: "Voice",
			blob,
			duration: Math.round(duration * 10) / 10,
			fileName: `voice.${extensionFor(mimeType)}`,
			previewUrl: URL.createObjectURL(blob),
			progress: 0,
			status: "uploading",
		})
		startUpload(id)
	}

	/** An audio file picked from the device. Returns an error message, or "". */
	async function addAudioFile(file: File, maxSeconds: number): Promise<string> {
		const ext = (file.name.split(".").pop() || "").toLowerCase()
		if (!["mp3", "m4a", "ogg", "webm", "aac", "mp4"].includes(ext) && !/audio\/(mpeg|mp4|aac|ogg|webm|x-m4a)/.test(file.type))
			return "Use an MP3, M4A, OGG or WebM audio file."
		if (file.size > MAX_AUDIO_BYTES) return `This audio file is too large. The limit is ${MAX_AUDIO_BYTES / 1024 / 1024} MB.`
		const duration = await audioDuration(file)
		if (duration == null) return "This audio file could not be read."
		if (duration > maxSeconds + 2) return `Audio can be at most ${Math.round(maxSeconds / 60)} minutes.`
		if (voice.value) remove(voice.value.id)
		const id = ++seq
		items.value.push({
			id,
			kind: "Voice",
			blob: file,
			duration: Math.round(duration * 10) / 10,
			fileName: `audio.${ext === "aac" || ext === "mp4" ? "m4a" : ext || extensionFor(file.type)}`,
			previewUrl: URL.createObjectURL(file),
			progress: 0,
			status: "uploading",
		})
		startUpload(id)
		return ""
	}

	function remove(id: number) {
		const item = find(id)
		if (!item) return
		if (item.status === "uploading") item.abort?.()
		URL.revokeObjectURL(item.previewUrl)
		items.value = items.value.filter((i) => i.id !== id)
	}

	function retry(id: number) {
		startUpload(id)
	}

	function reset() {
		for (const item of [...items.value]) remove(item.id)
	}

	onBeforeUnmount(reset)

	return { items, photos, voice, busy, failed, photoSlots, refs, addPhotos, setVoice, addAudioFile, remove, retry, reset }
}

export type Attachments = ReturnType<typeof useAttachments>
