<script setup lang="ts">
import { computed, ref, watch } from "vue"

import { initials } from "@/lib/format"

const props = withDefaults(
	defineProps<{ name?: string | null; photo?: string | null; size?: "xs" | "sm" | "md" | "lg" | "xl" }>(),
	{ size: "sm", photo: null },
)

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
const sizeClass = computed(
	() =>
		({
			xs: "h-5 w-5 text-[9px]",
			sm: "h-7 w-7 text-[11px]",
			md: "h-9 w-9 text-xs",
			lg: "h-11 w-11 text-sm",
			xl: "h-14 w-14 text-base",
		})[props.size],
)

/** a photo that fails to load falls back to the initials; one that loads fades in over them */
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
		class="relative inline-flex shrink-0 select-none items-center justify-center overflow-hidden rounded-full font-semibold"
		:class="[tone, sizeClass, showPhoto && loaded && 'ring-1 ring-inset ring-black/5']"
		:title="name || undefined"
		aria-hidden="true"
	>
		{{ initials(name) }}
		<img
			v-if="showPhoto"
			:src="photo!"
			alt=""
			loading="lazy"
			decoding="async"
			draggable="false"
			class="absolute inset-0 h-full w-full bg-white object-cover object-top transition-opacity duration-200"
			:class="loaded ? 'opacity-100' : 'opacity-0'"
			@load="loaded = true"
			@error="failed = true"
		/>
	</span>
</template>
