<script setup lang="ts" generic="T extends string">
defineProps<{ options: { value: T; label: string; count?: number }[]; label?: string }>()
const model = defineModel<T>({ required: true })
</script>

<template>
	<div class="inline-flex max-w-full overflow-x-auto rounded-xl bg-ink-100 p-1" role="tablist" :aria-label="label">
		<button
			v-for="o in options"
			:key="o.value"
			type="button"
			role="tab"
			:aria-selected="model === o.value"
			class="flex h-8 items-center gap-1.5 whitespace-nowrap rounded-lg px-3 text-[13px] font-medium transition"
			:class="model === o.value ? 'bg-white text-ink-900 shadow-sm' : 'text-ink-500 hover:text-ink-800'"
			@click="model = o.value"
		>
			{{ o.label }}
			<span
				v-if="o.count"
				class="rounded-full px-1.5 text-2xs font-semibold"
				:class="model === o.value ? 'bg-brand-50 text-brand-700' : 'bg-ink-200 text-ink-600'"
				>{{ o.count }}</span
			>
		</button>
	</div>
</template>
