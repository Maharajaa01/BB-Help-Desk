<script setup lang="ts">
import { computed } from "vue"

import type { IssueStatus } from "@/api/types"
import { STATUS_META, statusLabel } from "@/lib/labels"

const props = defineProps<{ status: IssueStatus; management?: boolean }>()
const meta = computed(() => STATUS_META[props.status] ?? STATUS_META.Received)
</script>

<template>
	<span
		class="inline-flex items-center gap-1.5 whitespace-nowrap rounded-full px-2 py-0.5 text-xs font-medium ring-1 ring-inset"
		:class="meta.tone"
	>
		<span class="h-1.5 w-1.5 rounded-full" :class="meta.dot" />
		{{ statusLabel(status, !!management) }}
	</span>
</template>
