<script setup lang="ts">
import type { SuggestionStatus } from "@/api/engagement"
import { SUGGESTION_STATUS_TONE } from "@/lib/engagement"

defineProps<{ status: SuggestionStatus }>()
</script>

<template>
	<span class="inline-flex items-center rounded-full px-2 py-0.5 text-xs font-medium ring-1 ring-inset" :class="SUGGESTION_STATUS_TONE[status]">
		{{ status }}
	</span>
</template>
