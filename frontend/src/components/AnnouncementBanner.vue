<script setup lang="ts">
/** Strong, persistent notice for critical / must-acknowledge announcements (until handled). */
import { ChevronRight, Siren } from "lucide-vue-next"
import { computed } from "vue"
import { useRoute } from "vue-router"

import { useSession } from "@/stores/session"

const session = useSession()
const route = useRoute()
const first = computed(() => {
	const list = session.boot?.pending_announcements ?? []
	return list.find((a) => !(route.name === "announcement" && route.params.name === a.name)) ?? null
})
const more = computed(() => Math.max(0, (session.boot?.pending_announcements?.length ?? 0) - 1))
</script>

<template>
	<RouterLink
		v-if="first"
		:to="{ name: 'announcement', params: { name: first.name } }"
		class="mb-4 flex items-center gap-3 rounded-2xl px-4 py-3 text-[14px] shadow-card"
		:class="first.priority === 'Critical' ? 'bg-red-600 text-white' : 'border border-amber-300 bg-amber-50 text-amber-950'"
		role="alert"
	>
		<Siren class="h-5 w-5 shrink-0" />
		<span class="min-w-0 flex-1">
			<span class="block text-xs font-medium opacity-80">{{ first.require_acknowledgement ? "Please read and acknowledge" : "Critical announcement" }}</span>
			<span class="block truncate font-semibold">{{ first.title }}</span>
		</span>
		<span v-if="more" class="text-xs opacity-80">+{{ more }} more</span>
		<ChevronRight class="h-5 w-5 shrink-0 opacity-80" />
	</RouterLink>
</template>
