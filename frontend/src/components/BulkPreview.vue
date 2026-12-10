<script setup lang="ts">
import { MAX_BULK_ITEMS } from "@/lib/bulk"

defineProps<{ items: string[]; noun: string; nounPlural: string }>()
</script>

<template>
	<div v-if="items.length" class="rounded-xl border border-ink-200 bg-ink-50 p-3">
		<p class="text-[13px] font-semibold" :class="items.length > MAX_BULK_ITEMS ? 'text-red-600' : 'text-ink-800'">
			{{ items.length }} {{ items.length === 1 ? noun : nounPlural }} will be created
			<span v-if="items.length > MAX_BULK_ITEMS" class="font-normal">· at most {{ MAX_BULK_ITEMS }} at a time</span>
		</p>
		<ol class="mt-2 max-h-48 space-y-1 overflow-y-auto text-[13px] text-ink-700">
			<li v-for="(item, i) in items" :key="i" class="flex gap-2">
				<span class="w-6 shrink-0 text-right tabular-nums text-ink-400">{{ i + 1 }}.</span>
				<span class="min-w-0 break-words">{{ item }}</span>
			</li>
		</ol>
	</div>
	<p v-else class="text-[12px] text-ink-500">
		Paste a list like <span class="font-mono">1. Clean lab, 2. Order chalk, 3. Fix fan</span> — or one per line.
	</p>
</template>
