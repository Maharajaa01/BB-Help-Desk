<script setup lang="ts">
import { AlertCircle, CheckCircle2, Info, X } from "lucide-vue-next"

import { useToasts } from "@/stores/toast"

const toasts = useToasts()
const ICONS = { success: CheckCircle2, error: AlertCircle, info: Info }
const TONES = { success: "text-emerald-600", error: "text-red-600", info: "text-brand-600" }
</script>

<template>
	<div
		class="pointer-events-none fixed inset-x-0 top-[calc(env(safe-area-inset-top)+0.75rem)] z-[60] flex flex-col items-center gap-2 px-3 sm:bottom-6 sm:left-auto sm:right-6 sm:top-auto sm:items-end"
		aria-live="polite"
	>
		<TransitionGroup
			enter-active-class="transition duration-200"
			enter-from-class="opacity-0 -translate-y-2 sm:translate-y-2"
			leave-active-class="transition duration-150"
			leave-to-class="opacity-0"
		>
			<div
				v-for="t in toasts.items"
				:key="t.id"
				class="pointer-events-auto flex w-full max-w-sm items-start gap-3 rounded-xl border border-ink-200 bg-white p-3.5 shadow-pop"
				:role="t.tone === 'error' ? 'alert' : 'status'"
			>
				<component :is="ICONS[t.tone]" class="mt-0.5 h-5 w-5 shrink-0" :class="TONES[t.tone]" aria-hidden="true" />
				<div class="min-w-0 flex-1">
					<p class="text-[14px] font-medium text-ink-900">{{ t.title }}</p>
					<p v-if="t.body" class="mt-0.5 text-[13px] text-ink-600">{{ t.body }}</p>
				</div>
				<button type="button" class="rounded p-0.5 text-ink-400 hover:text-ink-700" aria-label="Dismiss" @click="toasts.dismiss(t.id)">
					<X class="h-4 w-4" />
				</button>
			</div>
		</TransitionGroup>
	</div>
</template>
