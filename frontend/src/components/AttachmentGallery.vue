<script setup lang="ts">
import { ChevronLeft, ChevronRight, FileText } from "lucide-vue-next"
import { computed, ref } from "vue"

import type { Attachment } from "@/api/types"

import AudioPlayer from "./AudioPlayer.vue"
import ModalDialog from "./ui/ModalDialog.vue"

const props = defineProps<{ attachments: Attachment[]; small?: boolean }>()
const photos = computed(() => props.attachments.filter((a) => a.attachment_type === "Photo"))
const voices = computed(() => props.attachments.filter((a) => a.attachment_type === "Voice"))
const docs = computed(() => props.attachments.filter((a) => a.attachment_type === "File"))
function docName(url: string, i: number) {
	const m = /url=([^&]+)/.exec(url)
	const name = decodeURIComponent(m ? m[1]! : url).split("/").pop() || ""
	return name.toLowerCase().endsWith(".pdf") ? `Document ${i + 1} (PDF)` : name
}
const openIndex = ref<number | null>(null)

function step(delta: number) {
	if (openIndex.value === null) return
	const n = photos.value.length
	openIndex.value = (openIndex.value + delta + n) % n
}
</script>

<template>
	<div v-if="attachments.length" class="space-y-2.5">
		<div v-if="photos.length" class="flex flex-wrap gap-2">
			<button
				v-for="(p, i) in photos"
				:key="p.file_url"
				type="button"
				class="overflow-hidden rounded-xl border border-ink-200 bg-ink-100 transition hover:opacity-90"
				:class="small ? 'h-16 w-16' : 'h-24 w-24 sm:h-28 sm:w-28'"
				:aria-label="`Open photo ${i + 1}`"
				@click="openIndex = i"
			>
				<img :src="p.file_url" alt="" loading="lazy" class="h-full w-full object-cover" />
			</button>
		</div>
		<a
			v-for="(d, i) in docs"
			:key="d.file_url"
			:href="d.file_url"
			target="_blank"
			rel="noopener"
			class="flex items-center gap-2.5 rounded-xl border border-ink-200 bg-white px-3.5 py-2.5 text-[14px] text-ink-800 hover:border-brand-300"
		>
			<FileText class="h-5 w-5 shrink-0 text-red-600" /><span class="min-w-0 flex-1 truncate">{{ docName(d.file_url, i) }}</span>
			<span class="text-xs font-medium text-brand-700">Open</span>
		</a>
		<AudioPlayer v-for="v in voices" :key="v.file_url" :src="v.file_url" :known-duration="v.duration" :dense="small" />

		<ModalDialog :open="openIndex !== null" title="Photo" size="full" dark @close="openIndex = null">
			<div
				v-if="openIndex !== null"
				class="flex h-[92vh] items-center justify-center"
				tabindex="0"
				@keydown.left="step(-1)"
				@keydown.right="step(1)"
				@click.self="openIndex = null"
			>
				<img :src="photos[openIndex]?.file_url" alt="" class="max-h-full max-w-full rounded-lg object-contain" />
				<template v-if="photos.length > 1">
					<button
						type="button"
						class="absolute left-3 rounded-full bg-white/10 p-2 text-white hover:bg-white/20"
						aria-label="Previous photo"
						@click="step(-1)"
					>
						<ChevronLeft class="h-6 w-6" />
					</button>
					<button
						type="button"
						class="absolute right-3 rounded-full bg-white/10 p-2 text-white hover:bg-white/20"
						aria-label="Next photo"
						@click="step(1)"
					>
						<ChevronRight class="h-6 w-6" />
					</button>
					<span class="absolute bottom-4 left-1/2 -translate-x-1/2 text-[13px] text-white/80">
						{{ openIndex + 1 }} / {{ photos.length }}
					</span>
				</template>
			</div>
		</ModalDialog>
	</div>
</template>
