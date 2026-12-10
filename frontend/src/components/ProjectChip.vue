<script setup lang="ts">
/** Small "project" tag. ``link`` makes it open the project page (not inside another link). */
import { FolderKanban } from "lucide-vue-next"

defineProps<{ name: string; label?: string | null; link?: boolean }>()
</script>

<template>
	<RouterLink
		v-if="link"
		:to="{ name: 'project', params: { name } }"
		class="inline-flex max-w-full items-center gap-1 rounded-full bg-sky-50 px-2 py-0.5 text-[11px] font-medium text-sky-800 ring-1 ring-inset ring-sky-200 hover:bg-sky-100"
		:title="`Project: ${label || name}`"
		@click.stop
	>
		<FolderKanban class="h-3 w-3 shrink-0" aria-hidden="true" /><span class="truncate">{{ label || name }}</span>
	</RouterLink>
	<span
		v-else
		class="inline-flex max-w-full items-center gap-1 rounded-full bg-sky-50 px-2 py-0.5 text-[11px] font-medium text-sky-800 ring-1 ring-inset ring-sky-200"
		:title="`Project: ${label || name}`"
	>
		<FolderKanban class="h-3 w-3 shrink-0" aria-hidden="true" /><span class="truncate">{{ label || name }}</span>
	</span>
</template>
