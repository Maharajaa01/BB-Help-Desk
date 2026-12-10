<script setup lang="ts">
import ModalDialog from "./ModalDialog.vue"

defineProps<{ open: boolean; title?: string }>()
const emit = defineEmits<{ close: [] }>()
</script>

<template>
	<ModalDialog :open="open" :title="title" size="sm" @close="emit('close')">
		<div class="px-5 pb-[calc(env(safe-area-inset-bottom)+1.25rem)] pt-3 sm:pb-5">
			<div class="mx-auto mb-4 h-1.5 w-10 rounded-full bg-ink-200 sm:hidden" aria-hidden="true" />
			<h2 v-if="title" class="mb-3 text-[16px] font-semibold text-ink-900">{{ title }}</h2>
			<slot />
		</div>
	</ModalDialog>
</template>
