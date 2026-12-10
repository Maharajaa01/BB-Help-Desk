<script setup lang="ts">
import { Bell, BellOff, Send } from "lucide-vue-next"
import { computed, ref } from "vue"

import { sendTestPush } from "@/api/engagement"
import { disablePush, enablePush, pushState } from "@/lib/push"
import { useToasts } from "@/stores/toast"

const toasts = useToasts()
const busy = ref(false)
const testing = ref(false)

const hint = computed(
	() =>
		({
			loading: "Checking…",
			unavailable: "Not available right now.",
			unsupported: "This browser can't show notifications. Try Chrome, or install the app.",
			"needs-install": "Add the app to your Home Screen first (Me → Install), then open it from there.",
			denied: "Blocked. Allow notifications for this app in your phone's settings.",
			off: "Off on this device.",
			on: "On for this device.",
		})[pushState.value],
)

async function toggle() {
	busy.value = true
	try {
		if (pushState.value === "on") await disablePush()
		else if ((await enablePush()) === "denied") toasts.error("Notifications are blocked", "Allow them for this app in your phone's settings.")
	} catch (e) {
		toasts.error("Could not change notifications", (e as Error).message)
	} finally {
		busy.value = false
	}
}

async function test() {
	testing.value = true
	try {
		await sendTestPush()
		toasts.success("Test sent", "It should arrive in a few seconds.")
	} catch (e) {
		toasts.error("Test not sent", (e as Error).message)
	} finally {
		testing.value = false
	}
}
</script>

<template>
	<div v-if="pushState !== 'unavailable'">
		<div class="flex items-center gap-3 px-4 py-3.5">
			<Bell v-if="pushState === 'on'" class="h-5 w-5 text-brand-600" />
			<BellOff v-else class="h-5 w-5 text-ink-400" />
			<div class="min-w-0 flex-1">
				<p class="text-ink-800">Phone notifications</p>
				<p class="text-xs text-ink-500">{{ hint }}</p>
			</div>
			<button
				v-if="pushState === 'on' || pushState === 'off'"
				type="button"
				role="switch"
				:aria-checked="pushState === 'on'"
				aria-label="Phone notifications"
				class="relative h-7 w-12 shrink-0 rounded-full transition-colors disabled:opacity-60"
				:class="pushState === 'on' ? 'bg-brand-600' : 'bg-ink-200'"
				:disabled="busy"
				@click="toggle"
			>
				<span
					class="absolute top-0.5 h-6 w-6 rounded-full bg-white shadow transition-all"
					:class="pushState === 'on' ? 'left-[1.375rem]' : 'left-0.5'"
				/>
			</button>
		</div>
		<button
			v-if="pushState === 'on'"
			type="button"
			class="flex w-full items-center gap-3 border-t border-ink-100 px-4 py-3 text-left text-[13px] text-brand-700 active:bg-ink-50 disabled:opacity-60"
			:disabled="testing"
			@click="test"
		>
			<Send class="h-4 w-4" /> Send a test notification
		</button>
	</div>
</template>
