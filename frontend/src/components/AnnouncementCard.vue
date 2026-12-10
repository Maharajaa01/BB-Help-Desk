<script setup lang="ts">
import { CheckCircle2, Megaphone, Paperclip, Pin, Siren } from "lucide-vue-next"

import type { AnnouncementCard } from "@/api/engagement"
import { formatDate } from "@/lib/format"
import { PRIORITY_TONE } from "@/lib/engagement"

defineProps<{ a: AnnouncementCard }>()
</script>

<template>
	<RouterLink
		:to="{ name: 'announcement', params: { name: a.name } }"
		class="card group relative block overflow-hidden p-4 transition hover:border-ink-300 active:scale-[.99]"
		:class="a.priority === 'Critical' ? 'border-red-300 bg-red-50/40' : ''"
	>
		<span v-if="a.priority === 'Critical'" class="absolute inset-y-0 left-0 w-1 bg-red-600" aria-hidden="true" />
		<div class="flex items-start gap-3">
			<span
				class="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl"
				:class="a.priority === 'Critical' ? 'bg-red-600 text-white' : a.priority === 'Important' ? 'bg-amber-50 text-amber-700' : 'bg-brand-50 text-brand-600'"
			>
				<Siren v-if="a.priority === 'Critical'" class="h-5 w-5" />
				<Megaphone v-else class="h-5 w-5" />
			</span>
			<div class="min-w-0 flex-1">
				<div class="flex flex-wrap items-center gap-1.5 text-xs">
					<span v-if="a.pinned" class="inline-flex items-center gap-1 font-medium text-brand-700"><Pin class="h-3 w-3" /> Pinned</span>
					<span v-if="a.priority !== 'Normal'" class="rounded-full px-2 py-0.5 font-medium ring-1 ring-inset" :class="PRIORITY_TONE[a.priority]">{{ a.priority }}</span>
					<span class="text-ink-500">{{ a.category }}</span>
					<span v-if="!a.viewed" class="ml-auto inline-flex items-center gap-1 font-medium text-brand-700"><span class="h-2 w-2 rounded-full bg-brand-600" />New</span>
				</div>
				<h3 class="mt-1 text-[15px] font-semibold leading-snug text-ink-900" :class="!a.viewed && 'font-bold'">{{ a.title }}</h3>
				<p class="mt-1 line-clamp-2 text-[13px] leading-relaxed text-ink-600">{{ a.excerpt }}</p>
				<div class="mt-2 flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-ink-500">
					<span>{{ a.author }} · {{ formatDate(a.publish_date) }}</span>
					<span v-if="a.attachment_count" class="inline-flex items-center gap-1"><Paperclip class="h-3.5 w-3.5" />{{ a.attachment_count }}</span>
					<span v-if="a.require_acknowledgement && a.acknowledged" class="inline-flex items-center gap-1 text-emerald-700"><CheckCircle2 class="h-3.5 w-3.5" /> Acknowledged</span>
					<span v-else-if="a.require_acknowledgement" class="font-medium text-amber-700">Please acknowledge</span>
				</div>
			</div>
		</div>
	</RouterLink>
</template>
