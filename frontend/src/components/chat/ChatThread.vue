<script setup lang="ts">
import { CheckCircle2, Lock, RotateCcw } from "lucide-vue-next"
import { computed } from "vue"

import AttachmentGallery from "@/components/AttachmentGallery.vue"
import UserAvatar from "@/components/ui/UserAvatar.vue"
import { type ChatItem, type ChatMessage, clockTime, dayLabel, sortItems, timeOf } from "@/lib/chat"
import { formatDateTime } from "@/lib/format"

const props = defineProps<{ items: ChatItem[]; emptyText?: string }>()

const GROUP_GAP_MS = 5 * 60_000

type Row =
	| { type: "day"; key: string; label: string }
	| { type: "event"; key: string; item: Extract<ChatItem, { kind: "event" }> }
	| { type: "message"; key: string; item: ChatMessage; first: boolean; last: boolean }

const rows = computed<Row[]>(() => {
	const out: Row[] = []
	let day = ""
	let prev: ChatMessage | null = null
	for (const item of sortItems(props.items)) {
		const label = dayLabel(item.at)
		if (label !== day) {
			day = label
			prev = null
			out.push({ type: "day", key: `day-${item.id}`, label })
		}
		if (item.kind === "event") {
			prev = null
			out.push({ type: "event", key: item.id, item })
			continue
		}
		const continues =
			!!prev &&
			prev.author === item.author &&
			prev.mine === item.mine &&
			prev.tone === item.tone &&
			timeOf(item.at) - timeOf(prev.at) < GROUP_GAP_MS
		if (continues) {
			const last = out[out.length - 1]
			if (last?.type === "message") last.last = false
		}
		out.push({ type: "message", key: item.id, item, first: !continues, last: true })
		prev = item
	}
	return out
})

function bubbleClass(m: ChatMessage, first: boolean) {
	const tone =
		m.tone === "internal"
			? "bg-amber-50 ring-amber-200"
			: m.tone === "solution"
				? "bg-violet-50 ring-violet-200"
				: m.mine
					? "bg-brand-50 ring-brand-100"
					: "bg-white ring-ink-200/80"
	const corner = first ? (m.mine ? "rounded-tr-md" : "rounded-tl-md") : ""
	return [tone, corner]
}
</script>

<template>
	<div>
		<p v-if="!items.length && emptyText" class="py-8 text-center text-[13px] text-ink-500">{{ emptyText }}</p>
		<ol class="space-y-0.5" aria-label="Conversation">
			<li v-for="row in rows" :key="row.key">
				<!-- day separator -->
				<div v-if="row.type === 'day'" class="flex justify-center py-3">
					<span class="rounded-full bg-ink-100 px-3 py-1 text-[11px] font-medium text-ink-600">{{ row.label }}</span>
				</div>

				<!-- system event -->
				<div v-else-if="row.type === 'event'" class="flex flex-col items-center py-2 text-center animate-fade-up">
					<span
						class="inline-flex max-w-[90%] items-center gap-1.5 rounded-full px-3 py-1 text-xs"
						:class="
							row.item.tone === 'closed'
								? 'bg-emerald-50 text-emerald-800 ring-1 ring-emerald-200'
								: row.item.tone === 'reopened'
									? 'bg-amber-50 text-amber-800 ring-1 ring-amber-200'
									: 'bg-white/80 text-ink-600 ring-1 ring-ink-200'
						"
					>
						<CheckCircle2 v-if="row.item.tone === 'closed'" class="h-3.5 w-3.5 shrink-0" />
						<RotateCcw v-else-if="row.item.tone === 'reopened'" class="h-3.5 w-3.5 shrink-0" />
						<span>{{ row.item.text }}</span>
						<time class="text-ink-400" :title="formatDateTime(row.item.at)">· {{ clockTime(row.item.at) }}</time>
					</span>
					<p v-if="row.item.note" class="mt-1 max-w-[85%] whitespace-pre-wrap break-words text-[13px] italic text-ink-600">
						“{{ row.item.note }}”
					</p>
				</div>

				<!-- message bubble -->
				<div
					v-else
					class="flex items-end gap-2 animate-fade-up"
					:class="[row.item.mine ? 'justify-end pl-10 sm:pl-16' : 'pr-10 sm:pr-16', row.first ? 'pt-2' : '']"
				>
					<template v-if="!row.item.mine">
						<UserAvatar v-if="row.last" :name="row.item.author" class="mb-0.5" />
						<span v-else class="w-7 shrink-0" aria-hidden="true" />
					</template>
					<div class="min-w-0 max-w-full rounded-2xl px-3 py-2 shadow-[0_1px_1px_rgba(15,23,42,.06)] ring-1" :class="bubbleClass(row.item, row.first)">
						<p v-if="row.first && (!row.item.mine || row.item.badge)" class="mb-0.5 flex flex-wrap items-center gap-x-1.5 text-[12px] font-semibold">
							<span v-if="!row.item.mine" class="text-ink-800">{{ row.item.author }}</span>
							<span
								v-if="row.item.badge"
								class="inline-flex items-center gap-1 font-medium"
								:class="row.item.tone === 'internal' ? 'text-amber-800' : row.item.tone === 'solution' ? 'text-violet-700' : 'text-brand-700'"
							>
								<Lock v-if="row.item.tone === 'internal'" class="h-3 w-3" />{{ row.item.badge }}
							</span>
						</p>
						<AttachmentGallery
							v-if="row.item.attachments.length"
							class="mb-1 mt-1 max-w-[17rem]"
							:class="row.item.attachments.some((a) => a.attachment_type !== 'Photo') && 'min-w-[14rem]'"
							:attachments="row.item.attachments"
							small
						/>
						<p v-if="row.item.text" class="whitespace-pre-wrap break-words text-[14.5px] leading-snug text-ink-800">
							{{ row.item.text }}<span class="inline-block w-12" aria-hidden="true" />
						</p>
						<time
							class="-mt-3.5 block text-right text-[10.5px] leading-none text-ink-400"
							:class="!row.item.text && '!mt-0.5'"
							:title="formatDateTime(row.item.at)"
						>
							{{ clockTime(row.item.at) }}
						</time>
					</div>
				</div>
			</li>
		</ol>
	</div>
</template>
