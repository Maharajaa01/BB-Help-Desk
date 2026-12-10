<script setup lang="ts">
import { BellRing, X } from "lucide-vue-next"
import { computed, ref } from "vue"

import { prefs } from "@/lib/pwa"
import { enablePush, pushState } from "@/lib/push"
import { useToasts } from "@/stores/toast"

const toasts = useToasts()
const dismissed = ref(prefs.get("push-dismissed") === "1")
const busy = ref(false)
// iPhone Safari tabs are covered by the install card: push needs the Home Screen app there
const visible = computed(() => !dismissed.value && pushState.value === "off")

async function turnOn() {
	busy.value = true
	try {
		const state = await enablePush()
		if (state === "on") toasts.success("Notifications on", "You'll hear about replies and updates on this phone.")
		else if (state === "denied") toasts.error("Notifications are blocked", "Allow them for this app in your phone's settings.")
	} catch (e) {
		toasts.error("Could not turn on notifications", (e as Error).message)
	} finally {
		busy.value = false
	}
}
function dismiss() {
	dismissed.value = true
	prefs.set("push-dismissed", "1")
}
</script>

<template>
	<div v-if="visible" class="card flex items-center gap-3 p-3.5">
		<span class="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl bg-brand-50">
			<BellRing class="h-5 w-5 text-brand-600" />
		</span>
		<div class="min-w-0 flex-1">
			<p class="text-[14px] font-semibold text-ink-900">Get notified</p>
			<p class="text-xs text-ink-500">Replies, status changes and closed issues on this phone.</p>
		</div>
		<button
			type="button"
			class="inline-flex h-9 items-center rounded-xl bg-brand-600 px-3 text-[13px] font-semibold text-white active:scale-95 disabled:opacity-60"
			:disabled="busy"
			@click="turnOn"
		>
			Turn on
		</button>
		<button type="button" class="rounded-lg p-1.5 text-ink-400" aria-label="Not now" @click="dismiss">
			<X class="h-4 w-4" />
		</button>
	</div>
</template>
