<script setup lang="ts">
import { Download, Share, SquarePlus, X } from "lucide-vue-next"
import { computed, ref } from "vue"

import { APP_ICON, canInstall, isIOS, isStandalone, prefs, promptInstall } from "@/lib/pwa"

import BottomSheet from "./ui/BottomSheet.vue"

const dismissed = ref(prefs.get("install-dismissed") === "1")
const iosHelp = ref(false)
const ios = isIOS()
const visible = computed(() => !dismissed.value && !isStandalone() && (canInstall.value || ios))

async function install() {
	if (ios) iosHelp.value = true
	else await promptInstall()
}
function dismiss() {
	dismissed.value = true
	prefs.set("install-dismissed", "1")
}
</script>

<template>
	<div v-if="visible" class="card flex items-center gap-3 p-3.5 lg:hidden">
		<img :src="APP_ICON" alt="" class="h-11 w-11 rounded-xl" />
		<div class="min-w-0 flex-1">
			<p class="text-[14px] font-semibold text-ink-900">Get the app</p>
			<p class="text-xs text-ink-500">Open the helpdesk from your home screen.</p>
		</div>
		<button type="button" class="inline-flex h-9 items-center gap-1.5 rounded-xl bg-brand-600 px-3 text-[13px] font-semibold text-white active:scale-95" @click="install">
			<Download class="h-4 w-4" /> Install
		</button>
		<button type="button" class="rounded-lg p-1.5 text-ink-400" aria-label="Not now" @click="dismiss">
			<X class="h-4 w-4" />
		</button>
	</div>

	<BottomSheet :open="iosHelp" title="Add to your Home Screen" @close="iosHelp = false">
		<ol class="space-y-4 text-[14px] text-ink-700">
			<li class="flex items-center gap-3">
				<span class="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-ink-100"><Share class="h-5 w-5 text-brand-600" /></span>
				<span>Tap the <b>Share</b> button in Safari's toolbar.</span>
			</li>
			<li class="flex items-center gap-3">
				<span class="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-ink-100"><SquarePlus class="h-5 w-5 text-brand-600" /></span>
				<span>Choose <b>Add to Home Screen</b>, then tap <b>Add</b>.</span>
			</li>
		</ol>
		<p class="mt-4 text-xs text-ink-500">Use Safari for this; other iPhone browsers may not offer it.</p>
	</BottomSheet>
</template>
