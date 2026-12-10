<script setup lang="ts">
import type { Component } from "vue"

defineProps<{
	label: string
	value: string | number | null
	icon?: Component
	tone?: string
	hint?: string
	/** render as a button (e.g. a filter) */
	interactive?: boolean
	active?: boolean
}>()
</script>

<template>
	<component
		:is="interactive ? 'button' : 'div'"
		:type="interactive ? 'button' : undefined"
		:aria-pressed="interactive ? !!active : undefined"
		class="card flex items-center gap-3 p-3.5 text-left sm:p-4"
		:class="interactive && ['transition hover:border-brand-300 hover:shadow-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-500', active && '!border-brand-500 ring-2 ring-brand-500/30']"
	>
		<span v-if="icon" class="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl" :class="tone || 'bg-brand-50 text-brand-600'">
			<component :is="icon" class="h-5 w-5" aria-hidden="true" />
		</span>
		<div class="min-w-0">
			<p class="text-xl font-semibold tabular-nums text-ink-900">{{ value ?? "—" }}</p>
			<p class="text-xs leading-tight text-ink-500">{{ label }}</p>
			<p v-if="hint" class="truncate text-2xs text-ink-400">{{ hint }}</p>
		</div>
	</component>
</template>
