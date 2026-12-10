<script setup lang="ts">
import { ArrowDown, Loader2 } from "lucide-vue-next"

defineProps<{ distance: number; refreshing: boolean; threshold: number }>()
</script>

<template>
	<div
		class="flex items-end justify-center overflow-hidden lg:hidden"
		:class="!distance && 'transition-[height] duration-200'"
		:style="{ height: `${distance}px` }"
		aria-hidden="true"
	>
		<span class="mb-2 flex h-9 w-9 items-center justify-center rounded-full bg-white text-brand-600 shadow-card ring-1 ring-ink-200">
			<Loader2 v-if="refreshing" class="h-[18px] w-[18px] animate-spin" />
			<ArrowDown
				v-else
				class="h-[18px] w-[18px] transition-transform"
				:class="distance >= threshold && 'rotate-180'"
			/>
		</span>
	</div>
</template>
