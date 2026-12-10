<script setup lang="ts">
import type { Component } from "vue"

defineProps<{ icon?: Component; title: string; body?: string }>()
</script>

<template>
	<div class="flex flex-col items-center px-6 py-12 text-center">
		<div v-if="icon" class="mb-4 flex h-12 w-12 items-center justify-center rounded-2xl bg-ink-100 text-ink-500">
			<component :is="icon" class="h-6 w-6" aria-hidden="true" />
		</div>
		<p class="text-[15px] font-semibold text-ink-900">{{ title }}</p>
		<p v-if="body" class="mt-1 max-w-sm text-[13px] text-ink-500">{{ body }}</p>
		<div v-if="$slots.default" class="mt-5"><slot /></div>
	</div>
</template>
