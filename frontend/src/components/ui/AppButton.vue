<script setup lang="ts">
import { Loader2 } from "lucide-vue-next"
import { computed } from "vue"

const props = withDefaults(
	defineProps<{
		variant?: "primary" | "secondary" | "ghost" | "danger" | "subtle"
		size?: "sm" | "md" | "lg"
		loading?: boolean
		disabled?: boolean
		type?: "button" | "submit"
		block?: boolean
	}>(),
	{ variant: "primary", size: "md", type: "button" },
)

const classes = computed(() => [
	"inline-flex items-center justify-center gap-2 rounded-xl font-medium transition select-none",
	"disabled:cursor-not-allowed disabled:opacity-50 active:scale-[.98]",
	{
		sm: "h-8 px-3 text-[13px]",
		md: "h-10 px-4 text-[14px]",
		lg: "h-12 px-5 text-[15px]",
	}[props.size],
	{
		primary: "bg-brand-600 text-white shadow-sm hover:bg-brand-700",
		secondary: "border border-ink-200 bg-white text-ink-800 shadow-sm hover:bg-ink-50",
		ghost: "text-ink-600 hover:bg-ink-100 hover:text-ink-900",
		subtle: "bg-ink-100 text-ink-800 hover:bg-ink-200",
		danger: "bg-red-600 text-white shadow-sm hover:bg-red-700",
	}[props.variant],
	props.block ? "w-full" : "",
])
</script>

<template>
	<button :type="type" :class="classes" :disabled="disabled || loading" :aria-busy="loading || undefined">
		<Loader2 v-if="loading" class="h-4 w-4 animate-spin" aria-hidden="true" />
		<slot />
	</button>
</template>
