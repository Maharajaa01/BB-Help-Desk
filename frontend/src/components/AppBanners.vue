<script setup lang="ts">
import { RefreshCw, WifiOff } from "lucide-vue-next"

import { applyUpdate, online, updateReady } from "@/lib/pwa"
</script>

<template>
	<Transition enter-active-class="transition duration-200" enter-from-class="-translate-y-full" leave-active-class="transition duration-200" leave-to-class="-translate-y-full">
		<div
			v-if="!online"
			class="fixed inset-x-0 top-0 z-[55] flex items-center justify-center gap-2 bg-ink-900 px-4 pb-2 text-[13px] font-medium text-white"
			style="padding-top: calc(env(safe-area-inset-top) + 0.5rem)"
			role="status"
		>
			<WifiOff class="h-4 w-4" /> You're offline. Changes will need a connection.
		</div>
	</Transition>
	<Transition enter-active-class="transition duration-200" enter-from-class="translate-y-4 opacity-0" leave-active-class="transition duration-150" leave-to-class="opacity-0">
		<div
			v-if="updateReady"
			class="fixed inset-x-3 bottom-[calc(env(safe-area-inset-bottom)+5.5rem)] z-[45] mx-auto flex max-w-md items-center gap-3 rounded-2xl bg-ink-900 px-4 py-3 text-white shadow-pop lg:bottom-6 lg:left-auto lg:right-6"
			role="status"
		>
			<RefreshCw class="h-5 w-5 shrink-0 text-brand-300" />
			<p class="flex-1 text-[13px]">A new version of BB Helpdesk is ready.</p>
			<button type="button" class="rounded-lg bg-white px-3 py-1.5 text-[13px] font-semibold text-ink-900" @click="applyUpdate">
				Update
			</button>
		</div>
	</Transition>
</template>
