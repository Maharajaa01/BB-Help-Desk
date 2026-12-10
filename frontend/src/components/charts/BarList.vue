<script setup lang="ts">
/**
 * Horizontal bars for magnitudes by category (one hue), value labels in ink, never colour alone.
 * Pass `colors` only for a diverging scale (e.g. satisfaction 1-5).
 */
import { computed } from "vue"

const props = withDefaults(
	defineProps<{
		items: { label: string; value: number; hint?: string }[]
		colors?: string[]
		format?: (v: number) => string
		empty?: string
		max?: number
	}>(),
	{ empty: "No data yet" },
)
const top = computed(() => props.max ?? Math.max(1, ...props.items.map((i) => i.value)))
const fmt = (v: number) => (props.format ? props.format(v) : String(v))
</script>

<template>
	<p v-if="!items.length || items.every((i) => !i.value)" class="py-8 text-center text-[13px] text-ink-400">{{ empty }}</p>
	<ul v-else class="space-y-2.5" role="list">
		<li v-for="(it, i) in items" :key="it.label" class="group" :title="it.hint || `${it.label}: ${fmt(it.value)}`">
			<div class="mb-1 flex items-baseline justify-between gap-3 text-[13px]">
				<span class="truncate text-ink-700">{{ it.label }}</span>
				<span class="shrink-0 font-medium tabular-nums text-ink-900">{{ fmt(it.value) }}<span v-if="it.hint" class="ml-1.5 font-normal text-ink-400">{{ it.hint }}</span></span>
			</div>
			<div class="h-2 overflow-hidden rounded-full bg-ink-100">
				<div
					class="h-full rounded-full transition-all duration-500 group-hover:brightness-110"
					:style="{ width: `${Math.max(it.value ? 2 : 0, (it.value / top) * 100)}%`, background: colors?.[i] ?? 'rgb(37 99 235)' }"
				/>
			</div>
		</li>
	</ul>
</template>
