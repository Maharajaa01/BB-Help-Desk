<script setup lang="ts">
/** A large rounded-square photo of a person. Set its size with a class (e.g. "h-24 w-24").
 *  Shows the initials until the photo loads, and keeps them if there is no photo or it fails. */
import { computed, ref, watch } from "vue"

import { initials } from "@/lib/format"

const props = defineProps<{ name?: string | null; photo?: string | null }>()

const PALETTE = [
	"bg-sky-100 text-sky-700",
	"bg-violet-100 text-violet-700",
	"bg-emerald-100 text-emerald-700",
	"bg-amber-100 text-amber-800",
	"bg-rose-100 text-rose-700",
	"bg-indigo-100 text-indigo-700",
	"bg-teal-100 text-teal-700",
]
const tone = computed(() => {
	let h = 0
	for (const ch of props.name || "") h = (h * 31 + ch.charCodeAt(0)) >>> 0
	return PALETTE[h % PALETTE.length]
})

const failed = ref(false)
const loaded = ref(false)
watch(
	() => props.photo,
	() => {
		failed.value = false
		loaded.value = false
	},
)
const showPhoto = computed(() => !!props.photo && !failed.value)
</script>

<template>
	<span
		class="relative inline-flex shrink-0 select-none items-center justify-center overflow-hidden rounded-2xl text-2xl font-bold ring-1 ring-inset ring-black/5"
		:class="tone"
		aria-hidden="true"
	>
		{{ initials(name) }}
		<img
			v-if="showPhoto"
			:src="photo!"
			alt=""
			decoding="async"
			draggable="false"
			class="absolute inset-0 h-full w-full bg-white object-cover object-top transition-opacity duration-200"
			:class="loaded ? 'opacity-100' : 'opacity-0'"
			@load="loaded = true"
			@error="failed = true"
		/>
	</span>
</template>
