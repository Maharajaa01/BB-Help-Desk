<script setup lang="ts">
import { ShieldOff, WifiOff } from "lucide-vue-next"
import { onMounted, watch } from "vue"
import { useRoute } from "vue-router"

import { logout } from "@/api/client"
import AppButton from "@/components/ui/AppButton.vue"
import ConfirmHost from "@/components/ui/ConfirmHost.vue"
import EmptyState from "@/components/ui/EmptyState.vue"
import SkeletonBlock from "@/components/ui/SkeletonBlock.vue"
import ToastHost from "@/components/ui/ToastHost.vue"
import AppShell from "@/layouts/AppShell.vue"
import { initPush } from "@/lib/push"
import { useSession } from "@/stores/session"

const session = useSession()
const route = useRoute()

onMounted(() => {
	if (!route.meta.public) session.load()
})

// phone notifications: link this device to the signed-in person once the boot data is in
watch(
	() => session.boot,
	(boot) => {
		if (boot?.has_access) initPush(boot.push?.app_id, boot.user)
	},
)

async function switchAccount() {
	await logout()
	window.location.replace("/bbhelp/login")
}
</script>

<template>
	<RouterView v-if="route.meta.public" />

	<div v-else-if="!session.boot && !session.error" class="min-h-[100dvh]" aria-busy="true">
		<div class="h-14 border-b border-ink-200/70 bg-white lg:hidden" />
		<div class="mx-auto max-w-3xl space-y-4 p-4 lg:pl-72 lg:pt-8">
			<SkeletonBlock class="h-8 w-48" />
			<div class="grid grid-cols-2 gap-3"><SkeletonBlock class="h-28 rounded-2xl" /><SkeletonBlock class="h-28 rounded-2xl" /></div>
			<SkeletonBlock class="h-48 rounded-2xl" />
		</div>
	</div>

	<div v-else-if="session.error" class="flex min-h-[100dvh] items-center justify-center p-6">
		<div class="card w-full max-w-md">
			<EmptyState :icon="WifiOff" title="Could not load the helpdesk" :body="session.error">
				<AppButton variant="secondary" @click="session.load()">Try again</AppButton>
			</EmptyState>
		</div>
	</div>

	<div v-else-if="!session.boot?.has_access" class="flex min-h-[100dvh] items-center justify-center p-6">
		<div class="card w-full max-w-md">
			<EmptyState
				:icon="ShieldOff"
				title="You don't have access yet"
				body="Your account is not set up for the helpdesk. Please ask the office to give you access."
			>
				<AppButton variant="secondary" @click="switchAccount">Sign in with another account</AppButton>
			</EmptyState>
		</div>
	</div>

	<AppShell v-else>
		<RouterView v-slot="{ Component, route: r }">
			<!-- fade only: a transform here would make position:fixed bars (submit bar) move with the page -->
			<Transition
				enter-active-class="transition-opacity duration-150 ease-out"
				enter-from-class="opacity-0"
				mode="out-in"
			>
				<component :is="Component" :key="r.fullPath.split('?')[0]" />
			</Transition>
		</RouterView>
	</AppShell>

	<ToastHost />
	<ConfirmHost />
</template>
