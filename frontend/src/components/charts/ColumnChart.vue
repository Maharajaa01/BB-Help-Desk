<script setup lang="ts">
/** Monthly columns (one series), baseline-anchored, rounded tops, hover tooltip, accessible table. */
import { computed, ref } from "vue"

const props = withDefaults(
	defineProps<{
		items: { label: string; value: number | null; tooltip?: string }[]
		height?: number
		format?: (v: number) => string
		max?: number
		unit?: string
	}>(),
	{ height: 160 },
)
const hover = ref<number | null>(null)
const top = computed(() => props.max ?? Math.max(1, ...props.items.map((i) => i.value ?? 0)))
const fmt = (v: number | null) => (v === null ? "—" : props.format ? props.format(v) : String(v))
</script>

<template>
	<div>
		<div class="relative flex items-end gap-[2px] border-b border-ink-200" :style="{ height: `${height}px` }" role="img" :aria-label="items.map((i) => `${i.label} ${fmt(i.value)}`).join(', ')">
			<div
				v-for="(it, i) in items"
				:key="it.label"
				class="relative flex h-full flex-1 items-end justify-center"
				@mouseenter="hover = i"
				@mouseleave="hover = null"
				@touchstart.passive="hover = i"
			>
				<div
					class="w-full max-w-[28px] rounded-t-[4px] transition-colors"
					:class="hover === i ? 'bg-brand-700' : 'bg-brand-500'"
					:style="{ height: it.value ? `${Math.max(2, (it.value / top) * 100)}%` : '0' }"
				/>
				<div
					v-if="hover === i"
					class="pointer-events-none absolute bottom-full z-10 mb-1 whitespace-nowrap rounded-lg bg-ink-900 px-2 py-1 text-xs text-white shadow-pop"
				>
					{{ it.tooltip || `${it.label}: ${fmt(it.value)}${unit ? " " + unit : ""}` }}
				</div>
			</div>
		</div>
		<div class="mt-1.5 flex gap-[2px] text-[10px] text-ink-400">
			<span v-for="(it, i) in items" :key="it.label" class="flex-1 truncate text-center" :class="i % 2 && items.length > 8 ? 'invisible sm:visible' : ''">{{ it.label }}</span>
		</div>
		<table class="sr-only">
			<tr v-for="it in items" :key="it.label"><th>{{ it.label }}</th><td>{{ fmt(it.value) }}</td></tr>
		</table>
	</div>
</template>
