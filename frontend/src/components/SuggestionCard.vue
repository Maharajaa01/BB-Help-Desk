<script setup lang="ts">
import { EyeOff, MessageCircle, MessageSquareReply, UserRound } from "lucide-vue-next"

import type { SuggestionCard } from "@/api/engagement"
import { timeAgo } from "@/lib/format"

import ProjectChip from "./ProjectChip.vue"
import SuggestionStatus from "./SuggestionStatus.vue"

defineProps<{ s: SuggestionCard }>()
</script>

<template>
	<RouterLink :to="{ name: 'suggestion', params: { name: s.name } }" class="card group flex gap-3 p-4 transition hover:border-ink-300 active:scale-[.99] sm:gap-4">
		<div class="min-w-0 flex-1">
			<div class="flex flex-wrap items-center gap-x-2 gap-y-1 text-xs text-ink-500">
				<template v-if="s.category !== 'Other'">
					<span>{{ s.category }}</span>
					<span aria-hidden="true">·</span>
				</template>
				<span>{{ timeAgo(s.creation) }}</span>
				<span v-if="s.hidden" class="inline-flex items-center gap-1 text-amber-700"><EyeOff class="h-3 w-3" /> Hidden</span>
				<span v-if="s.visibility === 'Management Only'" class="text-ink-400">Management only</span>
			</div>
			<h3 class="mt-1 text-[15px] font-semibold leading-snug text-ink-900 group-hover:text-brand-700">{{ s.title }}</h3>
			<p class="mt-1 line-clamp-2 text-[13px] leading-relaxed text-ink-600">{{ s.excerpt }}</p>
			<div class="mt-2.5 flex flex-wrap items-center gap-x-3 gap-y-1.5 text-xs text-ink-500">
				<SuggestionStatus :status="s.status" />
				<span class="inline-flex items-center gap-1"><UserRound class="h-3.5 w-3.5" />{{ s.mine ? "You" : s.author.name }}</span>
				<span v-if="s.comment_count" class="inline-flex items-center gap-1"><MessageCircle class="h-3.5 w-3.5" />{{ s.comment_count }}</span>
				<span v-if="s.has_response" class="inline-flex items-center gap-1 text-brand-700"><MessageSquareReply class="h-3.5 w-3.5" />Response</span>
				<ProjectChip v-if="s.project" :name="s.project" :label="s.project_name" />
			</div>
		</div>
	</RouterLink>
</template>
