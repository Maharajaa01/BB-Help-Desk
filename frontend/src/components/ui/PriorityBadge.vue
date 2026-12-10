<script setup lang="ts">
import { AlertTriangle, Lightbulb } from "lucide-vue-next"
import { computed } from "vue"

import type { Priority } from "@/api/types"
import { PRIORITY_META } from "@/lib/labels"

const props = defineProps<{ priority: Priority; hideNormal?: boolean }>()
const meta = computed(() => PRIORITY_META[props.priority] ?? PRIORITY_META.Normal)
</script>

<template>
	<span
		v-if="!(hideNormal && priority === 'Normal')"
		class="inline-flex items-center gap-1 whitespace-nowrap rounded-full px-2 py-0.5 text-xs font-medium ring-1 ring-inset"
		:class="meta.tone"
	>
		<AlertTriangle v-if="priority === 'Urgent'" class="h-3 w-3" aria-hidden="true" />
		<Lightbulb v-else-if="priority === 'Idea / Feedback'" class="h-3 w-3" aria-hidden="true" />
		{{ meta.label }}
	</span>
</template>
