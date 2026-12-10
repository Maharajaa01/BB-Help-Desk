<script setup lang="ts">
import { AlertCircle, CheckCircle2, Download, Eye, EyeOff, Lock, MailCheck, User, UserCog } from "lucide-vue-next"
import { computed, onMounted, ref } from "vue"
import { useRoute } from "vue-router"

import { login, requestPasswordReset, safeRedirect } from "@/api/client"
import { resetOptions } from "@/api/helpdesk"
import AppButton from "@/components/ui/AppButton.vue"
import BottomSheet from "@/components/ui/BottomSheet.vue"
import { APP_ICON as ICON, canInstall, isStandalone, online, promptInstall } from "@/lib/pwa"

const route = useRoute()
const usr = ref("")
const pwd = ref("")
const showPassword = ref(false)
const busy = ref(false)
const error = ref("")
const usrInput = ref<HTMLInputElement | null>(null)

const expired = computed(() => !!route.query.redirect)
const showInstall = computed(() => canInstall.value && !isStandalone())

async function submit() {
	error.value = ""
	if (!usr.value.trim() || !pwd.value) {
		error.value = "Enter your email or username and your password."
		return
	}
	busy.value = true
	try {
		await login(usr.value.trim(), pwd.value)
		// full load: the page must be rendered again for the new session's CSRF token
		window.location.replace(safeRedirect(route.query.redirect))
	} catch (e) {
		error.value = (e as Error).message
		pwd.value = ""
		busy.value = false
	}
}

onMounted(() => usrInput.value?.focus())

// ------------------------------------------------------------ forgot password
const forgot = ref(false)
const canEmail = ref<boolean | null>(null)
const resetEmail = ref("")
const resetBusy = ref(false)
const resetSent = ref(false)
const resetError = ref("")

async function openForgot() {
	forgot.value = true
	resetSent.value = false
	resetError.value = ""
	resetEmail.value = usr.value.includes("@") ? usr.value.trim() : ""
	if (canEmail.value === null) {
		try {
			canEmail.value = (await resetOptions()).email
		} catch {
			canEmail.value = false
		}
	}
}

async function sendReset() {
	resetError.value = ""
	const email = resetEmail.value.trim()
	if (!/^\S+@\S+\.\S+$/.test(email)) {
		resetError.value = "Enter the email address of your account."
		return
	}
	resetBusy.value = true
	try {
		await requestPasswordReset(email)
		resetSent.value = true
	} catch (e) {
		resetError.value = (e as Error).message
	} finally {
		resetBusy.value = false
	}
}
</script>

<template>
	<div
		class="flex min-h-[100dvh] flex-col bg-gradient-to-b from-brand-50 via-white to-ink-50"
		style="padding-top: env(safe-area-inset-top); padding-bottom: env(safe-area-inset-bottom)"
	>
		<main class="mx-auto flex w-full max-w-sm flex-1 flex-col justify-center px-6 py-10">
			<div class="mb-8 text-center animate-fade-up">
				<img :src="ICON" alt="" class="mx-auto h-20 w-20 rounded-[1.4rem] shadow-pop" />
				<h1 class="mt-5 text-2xl font-semibold tracking-tight text-ink-900">BB Helpdesk</h1>
				<p class="mt-1 text-[14px] text-ink-500">Black Building Academy</p>
			</div>

			<form class="space-y-4 animate-fade-up" novalidate @submit.prevent="submit">
				<p v-if="expired && !error" class="rounded-xl bg-brand-50 px-3.5 py-2.5 text-[13px] text-brand-800">
					Please sign in to continue.
				</p>
				<div
					v-if="error"
					class="flex items-start gap-2 rounded-xl border border-red-200 bg-red-50 px-3.5 py-2.5 text-[13px] text-red-700"
					role="alert"
				>
					<AlertCircle class="mt-0.5 h-4 w-4 shrink-0" /> {{ error }}
				</div>
				<p v-if="!online" class="rounded-xl bg-amber-50 px-3.5 py-2.5 text-[13px] text-amber-800">
					You're offline. Connect to the internet to sign in.
				</p>

				<div>
					<label for="usr" class="label">Email or username</label>
					<div class="relative">
						<User class="pointer-events-none absolute left-3.5 top-1/2 h-[18px] w-[18px] -translate-y-1/2 text-ink-400" />
						<input
							id="usr"
							ref="usrInput"
							v-model="usr"
							type="text"
							inputmode="email"
							autocomplete="username"
							autocapitalize="none"
							autocorrect="off"
							spellcheck="false"
							class="input h-12 pl-11"
							placeholder="you@example.com"
							:disabled="busy"
						/>
					</div>
				</div>

				<div>
					<label for="pwd" class="label">Password</label>
					<div class="relative">
						<Lock class="pointer-events-none absolute left-3.5 top-1/2 h-[18px] w-[18px] -translate-y-1/2 text-ink-400" />
						<input
							id="pwd"
							v-model="pwd"
							:type="showPassword ? 'text' : 'password'"
							autocomplete="current-password"
							class="input h-12 pl-11 pr-12"
							placeholder="Your ERP password"
							:disabled="busy"
						/>
						<button
							type="button"
							class="absolute right-1.5 top-1/2 flex h-9 w-9 -translate-y-1/2 items-center justify-center rounded-lg text-ink-400 hover:text-ink-700"
							:aria-label="showPassword ? 'Hide password' : 'Show password'"
							@click="showPassword = !showPassword"
						>
							<EyeOff v-if="showPassword" class="h-[18px] w-[18px]" />
							<Eye v-else class="h-[18px] w-[18px]" />
						</button>
					</div>
				</div>

				<AppButton type="submit" size="lg" block :loading="busy" :disabled="!online">Sign in</AppButton>

				<p class="text-center">
					<button type="button" class="text-[13px] font-medium text-brand-700 hover:underline" @click="openForgot">
						Forgot password?
					</button>
				</p>
			</form>
		</main>

		<footer class="px-6 pb-6 text-center">
			<button
				v-if="showInstall"
				type="button"
				class="mb-4 inline-flex items-center gap-2 rounded-full border border-ink-200 bg-white px-4 py-2 text-[13px] font-medium text-ink-700 shadow-card"
				@click="promptInstall"
			>
				<Download class="h-4 w-4" /> Install the app
			</button>
			<p class="text-xs text-ink-400">Use the same account you use for the academy ERP.</p>
		</footer>

		<BottomSheet :open="forgot" title="Forgot your password?" @close="forgot = false">
			<div v-if="canEmail === null" class="py-6 text-center text-[13px] text-ink-500">Loading…</div>

			<div v-else-if="resetSent" class="space-y-3 text-center">
				<MailCheck class="mx-auto h-10 w-10 text-emerald-600" />
				<p class="text-[14px] text-ink-700">
					If <b>{{ resetEmail }}</b> has an account, a reset link is on its way. Check your inbox (and spam folder).
				</p>
				<AppButton block @click="forgot = false">Back to sign in</AppButton>
			</div>

			<form v-else-if="canEmail" class="space-y-3" novalidate @submit.prevent="sendReset">
				<p class="text-[14px] text-ink-600">Enter your account email and we'll send you a link to set a new password.</p>
				<p v-if="resetError" class="rounded-xl bg-red-50 px-3.5 py-2.5 text-[13px] text-red-700" role="alert">{{ resetError }}</p>
				<input v-model="resetEmail" type="email" inputmode="email" autocomplete="email" class="input h-12" placeholder="you@example.com" aria-label="Email" />
				<AppButton type="submit" block size="lg" :loading="resetBusy">Send reset link</AppButton>
				<p class="text-center text-xs text-ink-500">No email? Ask the MD to reset it for you.</p>
			</form>

			<div v-else class="space-y-4">
				<div class="flex gap-3 rounded-xl bg-brand-50 p-4 text-[14px] text-brand-900">
					<UserCog class="h-6 w-6 shrink-0 text-brand-600" />
					<p>Ask the <b>MD</b> to reset your password. They can do it from the app and will give you a temporary password.</p>
				</div>
				<ol class="space-y-2 text-[13px] text-ink-600">
					<li class="flex gap-2"><CheckCircle2 class="mt-0.5 h-4 w-4 shrink-0 text-emerald-600" /> Sign in with the temporary password.</li>
					<li class="flex gap-2"><CheckCircle2 class="mt-0.5 h-4 w-4 shrink-0 text-emerald-600" /> Go to <b>Me → Change password</b> and choose your own.</li>
				</ol>
				<AppButton block variant="secondary" @click="forgot = false">OK</AppButton>
			</div>
		</BottomSheet>
	</div>
</template>
