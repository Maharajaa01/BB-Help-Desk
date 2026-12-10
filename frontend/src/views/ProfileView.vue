<script setup lang="ts">
import {
	Briefcase,
	Building2,
	CheckCircle2,
	ChevronRight,
	Copy,
	Download,
	Eye,
	EyeOff,
	KeyRound,
	LogOut,
	Mail,
	Search,
	Share,
	ShieldCheck,
	SquarePlus,
	UserCog,
} from "lucide-vue-next"
import { computed, ref } from "vue"

import { logout } from "@/api/client"
import { changePassword, resettableUsers, resetUserPassword } from "@/api/helpdesk"
import type { Person } from "@/api/types"
import AppButton from "@/components/ui/AppButton.vue"
import PushSettings from "@/components/PushSettings.vue"
import BottomSheet from "@/components/ui/BottomSheet.vue"
import UserAvatar from "@/components/ui/UserAvatar.vue"
import { canInstall, isIOS, isStandalone, promptInstall } from "@/lib/pwa"
import { useConfirm } from "@/stores/confirm"
import { useSession } from "@/stores/session"
import { useToasts } from "@/stores/toast"

const session = useSession()
const confirm = useConfirm()
const employee = computed(() => session.boot?.employee)
const standalone = isStandalone()
const ios = isIOS()
const iosHelp = ref(false)
const signingOut = ref(false)

async function install() {
	if (ios) iosHelp.value = true
	else await promptInstall()
}

const toasts = useToasts()

// ------------------------------------------------------------ change my password
const pwSheet = ref(false)
const pw = ref({ old: "", next: "", again: "" })
const pwShow = ref(false)
const pwBusy = ref(false)
const pwError = ref("")
function openPw() {
	pw.value = { old: "", next: "", again: "" }
	pwError.value = ""
	pwShow.value = false
	pwSheet.value = true
}
async function savePw() {
	pwError.value = ""
	if (pw.value.next.length < 8) return (pwError.value = "Use at least 8 characters.")
	if (pw.value.next !== pw.value.again) return (pwError.value = "The new passwords don't match.")
	pwBusy.value = true
	try {
		await changePassword(pw.value.old, pw.value.next)
		pwSheet.value = false
		toasts.success("Password changed", "You've been signed out on your other devices.")
	} catch (e) {
		pwError.value = (e as Error).message
	} finally {
		pwBusy.value = false
	}
}

// ------------------------------------------------------------ MD: reset a staff password
const resetSheet = ref(false)
const people = ref<Person[] | null>(null)
const query = ref("")
const resetBusy = ref("")
const resetResult = ref<{ name: string; password: string } | null>(null)
const filtered = computed(() => {
	const q = query.value.trim().toLowerCase()
	return (people.value ?? []).filter((p) => !q || `${p.name} ${p.user}`.toLowerCase().includes(q))
})
async function openReset() {
	resetResult.value = null
	query.value = ""
	resetSheet.value = true
	try {
		people.value = await resettableUsers()
	} catch (e) {
		people.value = []
		toasts.error("Could not load staff", (e as Error).message)
	}
}
async function reset(p: Person) {
	const ok = await confirm.ask({
		title: `Reset ${p.name || p.user}'s password?`,
		body: "They will be signed out everywhere and must use the temporary password you'll see next.",
		confirmLabel: "Reset password",
		tone: "danger",
	})
	if (!ok) return
	resetBusy.value = p.user
	try {
		const res = await resetUserPassword(p.user)
		resetResult.value = { name: p.name || p.user, password: res.temporary_password }
	} catch (e) {
		toasts.error("Could not reset", (e as Error).message)
	} finally {
		resetBusy.value = ""
	}
}
async function copyTemp() {
	try {
		await navigator.clipboard.writeText(resetResult.value?.password ?? "")
		toasts.success("Copied")
	} catch {
		toasts.push("info", "Select the password and copy it manually.")
	}
}

async function signOut() {
	const ok = await confirm.ask({
		title: "Sign out?",
		body: "You will need your email and password to sign in again.",
		confirmLabel: "Sign out",
		tone: "danger",
	})
	if (!ok) return
	signingOut.value = true
	await logout()
	window.location.replace("/bbhelp/login")
}
</script>

<template>
	<div class="mx-auto max-w-lg space-y-5">
		<section class="card flex flex-col items-center px-6 pb-6 pt-8 text-center">
			<UserAvatar :name="session.displayName" size="lg" class="!h-20 !w-20 !text-2xl" />
			<h1 class="mt-4 text-xl font-semibold text-ink-900">{{ session.displayName }}</h1>
			<p v-if="employee?.designation" class="mt-0.5 text-[14px] text-ink-500">{{ employee.designation }}</p>
			<span class="mt-3 inline-flex items-center gap-1.5 rounded-full bg-brand-50 px-3 py-1 text-xs font-medium text-brand-700">
				<ShieldCheck class="h-3.5 w-3.5" /> {{ session.roleLabel }}
			</span>
		</section>

		<section class="card divide-y divide-ink-100 text-[14px]">
			<div class="flex items-center gap-3 px-4 py-3.5">
				<Mail class="h-5 w-5 text-ink-400" />
				<span class="min-w-0 flex-1 truncate text-ink-800">{{ session.boot?.user }}</span>
			</div>
			<div v-if="employee?.department" class="flex items-center gap-3 px-4 py-3.5">
				<Building2 class="h-5 w-5 text-ink-400" />
				<span class="min-w-0 flex-1 truncate text-ink-800">{{ employee.department }}</span>
			</div>
			<div v-if="employee?.name" class="flex items-center gap-3 px-4 py-3.5">
				<Briefcase class="h-5 w-5 text-ink-400" />
				<span class="min-w-0 flex-1 truncate text-ink-800">{{ employee.name }}</span>
			</div>
		</section>

		<section>
			<h2 class="section-title mb-2 px-1">Account &amp; app</h2>
			<div class="card divide-y divide-ink-100 text-[14px]">
				<div v-if="standalone" class="flex items-center gap-3 px-4 py-3.5 text-ink-700">
					<CheckCircle2 class="h-5 w-5 text-emerald-600" /> Installed on this device
				</div>
				<button
					v-else-if="canInstall || ios"
					type="button"
					class="flex w-full items-center gap-3 px-4 py-3.5 text-left active:bg-ink-50"
					@click="install"
				>
					<Download class="h-5 w-5 text-brand-600" />
					<span class="flex-1 text-ink-800">Install on this device</span>
					<ChevronRight class="h-4 w-4 text-ink-300" />
				</button>
				<PushSettings />
				<button type="button" class="flex w-full items-center gap-3 px-4 py-3.5 text-left active:bg-ink-50" @click="openPw">
					<KeyRound class="h-5 w-5 text-ink-400" />
					<span class="flex-1 text-ink-800">Change password</span>
					<ChevronRight class="h-4 w-4 text-ink-300" />
				</button>
				<button
					v-if="session.roles.md"
					type="button"
					class="flex w-full items-center gap-3 px-4 py-3.5 text-left active:bg-ink-50"
					@click="openReset"
				>
					<UserCog class="h-5 w-5 text-ink-400" />
					<span class="flex-1 text-ink-800">Reset a staff password</span>
					<ChevronRight class="h-4 w-4 text-ink-300" />
				</button>
				<button
					type="button"
					class="flex w-full items-center gap-3 px-4 py-3.5 text-left text-red-600 active:bg-red-50 disabled:opacity-60"
					:disabled="signingOut"
					@click="signOut"
				>
					<LogOut class="h-5 w-5" />
					<span class="flex-1 font-medium">Sign out</span>
				</button>
			</div>
		</section>

		<p class="pb-2 text-center text-xs text-ink-400">BB Helpdesk · Black Building Academy</p>

		<BottomSheet :open="pwSheet" title="Change password" @close="pwSheet = false">
			<form class="space-y-3" novalidate @submit.prevent="savePw">
				<div v-if="pwError" class="rounded-xl border border-red-200 bg-red-50 px-3.5 py-2.5 text-[13px] text-red-700" role="alert">
					{{ pwError }}
				</div>
				<input type="text" :value="session.boot?.user" autocomplete="username" class="hidden" aria-hidden="true" tabindex="-1" />
				<div>
					<label for="pw-old" class="label">Current password</label>
					<input id="pw-old" v-model="pw.old" :type="pwShow ? 'text' : 'password'" autocomplete="current-password" class="input h-12" />
				</div>
				<div>
					<label for="pw-new" class="label">New password</label>
					<input id="pw-new" v-model="pw.next" :type="pwShow ? 'text' : 'password'" autocomplete="new-password" class="input h-12" />
					<p class="mt-1 text-xs text-ink-500">At least 8 characters. Mix words, numbers and symbols.</p>
				</div>
				<div>
					<label for="pw-again" class="label">New password again</label>
					<input id="pw-again" v-model="pw.again" :type="pwShow ? 'text' : 'password'" autocomplete="new-password" class="input h-12" />
				</div>
				<button type="button" class="inline-flex items-center gap-1.5 text-[13px] font-medium text-ink-600" @click="pwShow = !pwShow">
					<EyeOff v-if="pwShow" class="h-4 w-4" /><Eye v-else class="h-4 w-4" /> {{ pwShow ? "Hide" : "Show" }} passwords
				</button>
				<AppButton type="submit" block size="lg" :loading="pwBusy" :disabled="!pw.old || !pw.next || !pw.again">Change password</AppButton>
			</form>
		</BottomSheet>

		<BottomSheet :open="resetSheet" title="Reset a staff password" @close="resetSheet = false">
			<div v-if="resetResult" class="space-y-4 text-center">
				<CheckCircle2 class="mx-auto h-10 w-10 text-emerald-600" />
				<p class="text-[14px] text-ink-700">Temporary password for <b>{{ resetResult.name }}</b>:</p>
				<p class="select-all rounded-xl bg-ink-100 px-4 py-3 font-mono text-xl tracking-wider text-ink-900">{{ resetResult.password }}</p>
				<AppButton variant="secondary" block @click="copyTemp"><Copy class="h-4 w-4" /> Copy</AppButton>
				<p class="text-[13px] text-ink-500">
					Give it to them in person. It is shown only once. They should change it under <b>Me → Change password</b> after signing in.
				</p>
				<AppButton block @click="resetSheet = false">Done</AppButton>
			</div>
			<div v-else class="space-y-3">
				<div class="relative">
					<Search class="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-400" />
					<input v-model="query" class="input pl-10" placeholder="Search staff" aria-label="Search staff" />
				</div>
				<ul class="max-h-[45dvh] divide-y divide-ink-100 overflow-y-auto">
					<li v-for="p in filtered" :key="p.user" class="flex items-center gap-3 py-2.5">
						<UserAvatar :name="p.name || p.user" />
						<div class="min-w-0 flex-1">
							<p class="truncate text-[14px] font-medium text-ink-900">{{ p.name || p.user }}</p>
							<p class="truncate text-xs text-ink-500">{{ p.user }}</p>
						</div>
						<AppButton size="sm" variant="secondary" :loading="resetBusy === p.user" @click="reset(p)">Reset</AppButton>
					</li>
					<li v-if="people && !filtered.length" class="py-6 text-center text-[13px] text-ink-500">No staff found.</li>
					<li v-if="!people" class="py-6 text-center text-[13px] text-ink-500">Loading…</li>
				</ul>
				<p class="text-xs text-ink-400">Admins (System Managers) aren't listed; reset those from the ERP.</p>
			</div>
		</BottomSheet>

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
		</BottomSheet>
	</div>
</template>
