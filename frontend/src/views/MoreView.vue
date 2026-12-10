<script setup lang="ts">
import { ChevronRight } from "lucide-vue-next"
import { computed } from "vue"

import UserAvatar from "@/components/ui/UserAvatar.vue"
import { menuFor } from "@/layouts/navigation"
import { useSession } from "@/stores/session"

const session = useSession()
const groups = computed(() => menuFor(session.roles, session.boot?.duty))
</script>

<template>
	<div class="mx-auto max-w-lg space-y-5">
		<RouterLink :to="{ name: 'me' }" class="card flex items-center gap-3.5 p-4 active:bg-ink-50">
			<UserAvatar :name="session.displayName" size="lg" />
			<div class="min-w-0 flex-1">
				<p class="truncate text-[16px] font-semibold text-ink-900">{{ session.displayName }}</p>
				<p class="truncate text-[13px] text-ink-500">{{ session.roleLabel }} · Profile, password &amp; sign out</p>
			</div>
			<ChevronRight class="h-5 w-5 text-ink-300" />
		</RouterLink>
		<section v-for="g in groups" :key="g.title">
			<h2 class="section-title mb-2 px-1">{{ g.title }}</h2>
			<div class="card divide-y divide-ink-100">
				<RouterLink v-for="item in g.items" :key="item.key" :to="item.to" class="flex items-center gap-3 px-4 py-3.5 text-[14px] active:bg-ink-50">
					<component :is="item.icon" class="h-5 w-5 text-ink-400" />
					<span class="flex-1 text-ink-800">{{ item.label }}</span>
					<ChevronRight class="h-4 w-4 text-ink-300" />
				</RouterLink>
			</div>
		</section>
	</div>
</template>
