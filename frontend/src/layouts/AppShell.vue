<script setup lang="ts">
import { AlertTriangle, ChevronLeft, ChevronRight, ClipboardList, Lightbulb, ListTodo, LogOut, Plus } from "lucide-vue-next"
import { computed, ref, watch } from "vue"
import { useRoute, useRouter } from "vue-router"

import { logout } from "@/api/client"
import AnnouncementBanner from "@/components/AnnouncementBanner.vue"
import AppBanners from "@/components/AppBanners.vue"
import NotificationBell from "@/components/NotificationBell.vue"
import AppButton from "@/components/ui/AppButton.vue"
import BottomSheet from "@/components/ui/BottomSheet.vue"
import UserAvatar from "@/components/ui/UserAvatar.vue"
import { APP_ICON } from "@/lib/pwa"
import { useConfirm } from "@/stores/confirm"
import { useSession } from "@/stores/session"

import { activeKey, navFor, tabActive, tabsFor } from "./navigation"

const session = useSession()
const route = useRoute()
const router = useRouter()

const nav = computed(() => navFor(session.roles, session.boot?.duty))
const tabs = computed(() => tabsFor(session.roles))
const active = computed(() => activeKey(route))
const sub = computed(() => !!route.meta.sub)
const title = computed(() => {
	if (route.name === "issue") return String(route.params.name || "Issue")
	if (route.name === "new") return "Report a problem"
	return route.meta.title || ""
})

const sheetOpen = ref(false)

watch(() => route.fullPath, () => (sheetOpen.value = false))

function goBack() {
	const state = window.history.state as { back?: string | null } | null
	if (state?.back) router.back()
	else router.push({ name: route.meta.backTo || "home" })
}

const confirm = useConfirm()
async function signOut() {
	const ok = await confirm.ask({ title: "Sign out?", confirmLabel: "Sign out", tone: "danger" })
	if (!ok) return
	await logout()
	window.location.replace("/bbhelp/login")
}

function choose(mode: "problem" | "idea" | "todo" | "task") {
	sheetOpen.value = false
	if (mode === "task") router.push({ name: "tasks", query: { new: "1" } })
	else if (mode === "todo") router.push({ name: "todos", query: { new: "1" } })
	else router.push(mode === "idea" ? { name: "suggestion-new" } : { name: "new" })
}
</script>

<template>
	<div class="min-h-[100dvh]">
		<AppBanners />

		<!-- desktop sidebar -->
		<aside class="fixed inset-y-0 left-0 z-30 hidden w-64 flex-col border-r border-ink-200/80 bg-white lg:flex">
			<div class="flex h-16 items-center gap-2.5 pl-5 pr-2">
				<img :src="APP_ICON" alt="" class="h-8 w-8 rounded-lg" />
				<div class="flex-1 leading-tight">
					<p class="text-[15px] font-semibold tracking-tight text-ink-900">BB Helpdesk</p>
					<p class="text-2xs text-ink-500">Black Building Academy</p>
				</div>
				<NotificationBell />
			</div>
			<div class="px-4 pb-3 pt-1">
				<AppButton block @click="router.push({ name: 'new' })"><Plus class="h-4 w-4" /> Report a problem</AppButton>
			</div>
			<nav class="flex-1 space-y-4 overflow-y-auto px-3 py-2" aria-label="Main">
				<div v-for="group in nav" :key="group.title">
					<p class="px-3 pb-1 text-2xs font-semibold uppercase tracking-wider text-ink-400">{{ group.title }}</p>
					<div class="space-y-0.5">
						<RouterLink
							v-for="item in group.items"
							:key="item.key"
							:to="item.to"
							class="flex h-9 items-center gap-3 rounded-lg px-3 text-[14px] font-medium transition"
							:class="active === item.key ? 'bg-ink-100 text-ink-900' : 'text-ink-600 hover:bg-ink-50 hover:text-ink-900'"
							:aria-current="active === item.key ? 'page' : undefined"
						>
							<component :is="item.icon" class="h-[18px] w-[18px]" :class="active === item.key ? 'text-brand-600' : 'text-ink-400'" />
							{{ item.label }}
						</RouterLink>
					</div>
				</div>
			</nav>
			<div class="border-t border-ink-100 p-3">
				<RouterLink
					:to="{ name: 'me' }"
					class="flex items-center gap-3 rounded-xl px-2 py-2 transition hover:bg-ink-50"
					:class="active === 'me' && 'bg-ink-100'"
				>
					<UserAvatar :name="session.displayName" size="md" />
					<div class="min-w-0 flex-1">
						<p class="truncate text-[13px] font-medium text-ink-900">{{ session.displayName }}</p>
						<p class="truncate text-xs text-ink-500">{{ session.roleLabel }}</p>
					</div>
					<ChevronRight class="h-4 w-4 text-ink-300" />
				</RouterLink>
				<button
					type="button"
					class="mt-1 flex h-9 w-full items-center gap-3 rounded-lg px-3 text-[13px] font-medium text-ink-500 transition hover:bg-red-50 hover:text-red-600"
					@click="signOut"
				>
					<LogOut class="h-4 w-4" /> Sign out
				</button>
			</div>
		</aside>

		<!-- mobile app bar -->
		<header
			class="sticky top-0 z-20 border-b border-ink-200/70 bg-white/90 backdrop-blur-md lg:hidden"
			style="padding-top: env(safe-area-inset-top)"
		>
			<div class="flex h-14 items-center gap-1 px-2">
				<template v-if="sub">
					<button
						type="button"
						class="flex h-11 w-11 items-center justify-center rounded-full text-ink-700 active:bg-ink-100"
						aria-label="Back"
						@click="goBack"
					>
						<ChevronLeft class="h-6 w-6" />
					</button>
					<h1 class="min-w-0 flex-1 truncate text-[16px] font-semibold text-ink-900" :class="route.name === 'issue' && 'font-mono text-[15px]'">
						{{ title }}
					</h1>
					<span class="w-11" aria-hidden="true" />
				</template>
				<template v-else>
					<RouterLink :to="{ name: 'home' }" class="flex flex-1 items-center gap-2.5 px-2">
						<img :src="APP_ICON" alt="" class="h-8 w-8 rounded-[10px]" />
						<span class="text-[17px] font-semibold tracking-tight text-ink-900">BB Helpdesk</span>
					</RouterLink>
					<NotificationBell />
					<RouterLink :to="{ name: 'me' }" class="flex h-11 w-11 items-center justify-center rounded-full" aria-label="Your profile">
						<UserAvatar :name="session.displayName" />
					</RouterLink>
				</template>
			</div>
		</header>

		<main class="lg:pl-64" :class="sub ? 'pb-8 lg:pb-10' : 'pb-[calc(env(safe-area-inset-bottom)+6rem)] lg:pb-10'">
			<div class="mx-auto w-full max-w-5xl px-4 py-4 sm:px-6 lg:px-8 lg:py-8">
				<AnnouncementBanner />
				<slot />
			</div>
		</main>

		<!-- mobile bottom tab bar -->
		<nav
			v-if="!sub"
			class="fixed inset-x-0 bottom-0 z-30 border-t border-ink-200/80 bg-white/95 backdrop-blur-md lg:hidden"
			style="padding-bottom: env(safe-area-inset-bottom)"
			aria-label="Tabs"
		>
			<div class="mx-auto grid h-[4.25rem] max-w-lg grid-cols-5 items-stretch">
				<template v-for="(tab, i) in tabs" :key="tab.key">
					<button
						v-if="i === 2"
						type="button"
						class="flex items-center justify-center"
						aria-label="Report a problem, share an idea or add a to-do"
						aria-haspopup="dialog"
						@click="sheetOpen = true"
					>
						<span
							class="flex h-[3.25rem] w-[3.25rem] items-center justify-center rounded-2xl bg-brand-600 text-white shadow-[0_8px_20px_-6px_rgba(37,99,235,.6)] transition active:scale-95"
						>
							<Plus class="h-7 w-7" stroke-width="2.25" />
						</span>
					</button>
					<RouterLink
						:to="tab.to"
						class="relative flex select-none flex-col items-center justify-center gap-1 text-[11px] font-medium transition active:scale-95"
						:class="tabActive(tab.key, active) ? 'text-brand-600' : 'text-ink-500'"
						:aria-current="tabActive(tab.key, active) ? 'page' : undefined"
					>
						<span
							class="flex h-8 w-14 items-center justify-center rounded-full transition"
							:class="tabActive(tab.key, active) ? 'bg-brand-50' : ''"
						>
							<component :is="tab.icon" class="h-[22px] w-[22px]" :stroke-width="tabActive(tab.key, active) ? 2.25 : 1.75" />
						</span>
						{{ tab.label }}
					</RouterLink>
				</template>
			</div>
		</nav>

		<BottomSheet :open="sheetOpen" title="What would you like to do?" @close="sheetOpen = false">
			<div class="space-y-2.5">
				<button
					type="button"
					class="flex w-full items-center gap-4 rounded-2xl border border-ink-200 bg-white p-4 text-left transition active:scale-[.98] active:bg-ink-50"
					@click="choose('problem')"
				>
					<span class="flex h-12 w-12 shrink-0 items-center justify-center rounded-2xl bg-red-50 text-red-600">
						<AlertTriangle class="h-6 w-6" />
					</span>
					<span class="min-w-0 flex-1">
						<span class="block text-[15px] font-semibold text-ink-900">Report a Problem</span>
						<span class="mt-0.5 block text-[13px] text-ink-500">Complaint, classroom issue or a struggle</span>
					</span>
					<ChevronRight class="h-5 w-5 text-ink-300" />
				</button>
				<button
					type="button"
					class="flex w-full items-center gap-4 rounded-2xl border border-ink-200 bg-white p-4 text-left transition active:scale-[.98] active:bg-ink-50"
					@click="choose('idea')"
				>
					<span class="flex h-12 w-12 shrink-0 items-center justify-center rounded-2xl bg-amber-50 text-amber-600">
						<Lightbulb class="h-6 w-6" />
					</span>
					<span class="min-w-0 flex-1">
						<span class="block text-[15px] font-semibold text-ink-900">Share an Idea</span>
						<span class="mt-0.5 block text-[13px] text-ink-500">Suggest an improvement or cost cutting idea</span>
					</span>
					<ChevronRight class="h-5 w-5 text-ink-300" />
				</button>
				<button
					type="button"
					class="flex w-full items-center gap-4 rounded-2xl border border-ink-200 bg-white p-4 text-left transition active:scale-[.98] active:bg-ink-50"
					@click="choose('task')"
				>
					<span class="flex h-12 w-12 shrink-0 items-center justify-center rounded-2xl bg-sky-50 text-sky-600">
						<ClipboardList class="h-6 w-6" />
					</span>
					<span class="min-w-0 flex-1">
						<span class="block text-[15px] font-semibold text-ink-900">Add a Task</span>
						<span class="mt-0.5 block text-[13px] text-ink-500">
							{{ session.roles.management ? "For yourself or someone in your team" : "Work you are doing, so your team can see it" }}
						</span>
					</span>
					<ChevronRight class="h-5 w-5 text-ink-300" />
				</button>
				<button
					type="button"
					class="flex w-full items-center gap-4 rounded-2xl border border-ink-200 bg-white p-4 text-left transition active:scale-[.98] active:bg-ink-50"
					@click="choose('todo')"
				>
					<span class="flex h-12 w-12 shrink-0 items-center justify-center rounded-2xl bg-emerald-50 text-emerald-600">
						<ListTodo class="h-6 w-6" />
					</span>
					<span class="min-w-0 flex-1">
						<span class="block text-[15px] font-semibold text-ink-900">Add to My To-do</span>
						<span class="mt-0.5 block text-[13px] text-ink-500">A task or reminder for your own list</span>
					</span>
					<ChevronRight class="h-5 w-5 text-ink-300" />
				</button>
			</div>
		</BottomSheet>
	</div>
</template>
