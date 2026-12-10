<script setup lang="ts">
import { Bell, CheckCheck, Inbox } from "lucide-vue-next"
import { onBeforeUnmount, onMounted, ref } from "vue"
import { useRouter } from "vue-router"

import { inbox, markRead } from "@/api/engagement"
import type { Note } from "@/api/engagement"
import { timeAgo } from "@/lib/format"
import { useSession } from "@/stores/session"

import BottomSheet from "./ui/BottomSheet.vue"

const session = useSession()
const router = useRouter()
const open = ref(false)
const rows = ref<Note[] | null>(null)

async function refresh() {
	try {
		const res = await inbox()
		rows.value = res.rows
		if (session.boot) session.boot.unread_notifications = res.unread
	} catch {
		/* the badge is best effort */
	}
}
async function show() {
	open.value = true
	await refresh()
}
async function go(n: Note) {
	open.value = false
	if (!n.read) {
		n.read = 1
		markRead(n.name).then((r) => session.boot && (session.boot.unread_notifications = r.unread)).catch(() => undefined)
	}
	router.push(n.link)
}
async function readAll() {
	const r = await markRead()
	if (session.boot) session.boot.unread_notifications = r.unread
	rows.value?.forEach((n) => (n.read = 1))
}
const onFocus = () => document.visibilityState === "visible" && refresh()
let timer = 0
onMounted(() => {
	document.addEventListener("visibilitychange", onFocus)
	timer = window.setInterval(refresh, 120_000)
})
onBeforeUnmount(() => {
	document.removeEventListener("visibilitychange", onFocus)
	window.clearInterval(timer)
})
</script>

<template>
	<button
		type="button"
		class="relative flex h-11 w-11 items-center justify-center rounded-full text-ink-600 hover:bg-ink-100 active:bg-ink-100"
		:aria-label="session.boot?.unread_notifications ? `Notifications, ${session.boot.unread_notifications} unread` : 'Notifications'"
		aria-haspopup="dialog"
		@click="show"
	>
		<Bell class="h-[22px] w-[22px]" />
		<span
			v-if="session.boot?.unread_notifications"
			class="absolute right-1.5 top-1.5 flex h-[18px] min-w-[18px] items-center justify-center rounded-full bg-red-600 px-1 text-[10px] font-bold text-white ring-2 ring-white"
			>{{ session.boot.unread_notifications > 9 ? "9+" : session.boot.unread_notifications }}</span
		>
	</button>
	<BottomSheet :open="open" title="Notifications" @close="open = false">
		<div class="-mx-2 max-h-[60dvh] overflow-y-auto">
			<p v-if="!rows" class="py-8 text-center text-[13px] text-ink-500">Loading…</p>
			<div v-else-if="!rows.length" class="flex flex-col items-center gap-2 py-10 text-ink-500">
				<Inbox class="h-8 w-8 text-ink-300" /><p class="text-[13px]">You're all caught up.</p>
			</div>
			<button
				v-for="n in rows ?? []"
				:key="n.name"
				type="button"
				class="flex w-full items-start gap-3 rounded-xl px-2 py-2.5 text-left hover:bg-ink-50"
				@click="go(n)"
			>
				<span class="mt-1.5 h-2 w-2 shrink-0 rounded-full" :class="n.read ? 'bg-transparent' : 'bg-brand-600'" />
				<span class="min-w-0 flex-1">
					<span class="block text-[14px] leading-snug" :class="n.read ? 'text-ink-600' : 'font-medium text-ink-900'">{{ n.subject }}</span>
					<span class="text-xs text-ink-400">{{ timeAgo(n.creation) }}</span>
				</span>
			</button>
		</div>
		<button v-if="rows?.some((n) => !n.read)" type="button" class="mt-3 inline-flex items-center gap-1.5 text-[13px] font-medium text-brand-700" @click="readAll">
			<CheckCheck class="h-4 w-4" /> Mark all as read
		</button>
	</BottomSheet>
</template>
