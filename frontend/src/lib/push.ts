/**
 * Phone notifications (web push through OneSignal).
 *
 * The OneSignal page SDK loads only when the site has push switched on (boot.push.app_id).
 * The OneSignal app is a "Typical Site" setup, so the dashboard's worker settings win over
 * serviceWorkerPath below: the SDK installs /OneSignalSDKWorker.js (www/) at scope "/" and the
 * push subscription lives there. Remove that file only if the dashboard is switched to
 * "Custom Code" (then /bbhelp_sw.js, which also imports OneSignal's worker, is used). The device is linked to the signed-in
 * Frappe user with OneSignal.login(user); the server targets that external_id.
 *
 * iPhone/iPad: web push works only after "Add to Home Screen" (iOS 16.4+), so Safari tabs
 * report "needs-install" instead of "unsupported".
 */
import { ref } from "vue"

import { isIOS, isStandalone } from "./pwa"

const SDK_URL = "https://cdn.onesignal.com/sdks/web/v16/OneSignalSDK.page.js"

interface OneSignalApi {
	init(options: Record<string, unknown>): Promise<void>
	login(externalId: string): Promise<void>
	logout(): Promise<void>
	Notifications: {
		permission: boolean
		addEventListener(event: "permissionChange", cb: (granted: boolean) => void): void
	}
	User: {
		PushSubscription: {
			optedIn?: boolean
			id?: string | null
			optIn(): Promise<void>
			optOut(): Promise<void>
			addEventListener(event: "change", cb: () => void): void
		}
	}
}

declare global {
	interface Window {
		OneSignalDeferred?: ((os: OneSignalApi) => void | Promise<void>)[]
	}
}

/**
 * loading       SDK not ready yet
 * unavailable   push not switched on for the site, or the SDK could not load
 * unsupported   this browser has no web push
 * needs-install iPhone/iPad Safari tab: add the app to the Home Screen first
 * denied        the person blocked notifications in browser/phone settings
 * off / on      subscription state for this device
 */
export type PushState = "loading" | "unavailable" | "unsupported" | "needs-install" | "denied" | "off" | "on"

export const pushState = ref<PushState>("loading")
let started: Promise<OneSignalApi | null> | null = null

function browserSupportsPush(): boolean {
	return "serviceWorker" in navigator && "PushManager" in window && "Notification" in window
}

function refresh(os: OneSignalApi) {
	if (typeof Notification !== "undefined" && Notification.permission === "denied") pushState.value = "denied"
	else pushState.value = os.User.PushSubscription.optedIn ? "on" : "off"
}

/** Load the SDK and link this device to ``user``. Safe to call more than once. */
export function initPush(appId: string | null | undefined, user: string): Promise<OneSignalApi | null> {
	if (started) return started
	if (!appId || import.meta.env.DEV) {
		pushState.value = "unavailable"
		return (started = Promise.resolve(null))
	}
	if (!browserSupportsPush()) {
		pushState.value = isIOS() && !isStandalone() ? "needs-install" : "unsupported"
		return (started = Promise.resolve(null))
	}
	started = new Promise((resolve) => {
		const fail = (e?: unknown) => {
			if (e) console.warn("BB Helpdesk: push setup failed", e)
			pushState.value = "unavailable"
			resolve(null)
		}
		window.OneSignalDeferred = window.OneSignalDeferred || []
		window.OneSignalDeferred.push(async (os) => {
			try {
				await os.init({
					appId,
					// our worker at the site root, scoped to the app (see pwa.ts)
					serviceWorkerPath: "bbhelp_sw.js",
					serviceWorkerParam: { scope: "/bbhelp" },
					notifyButton: { enable: false },
					welcomeNotification: { disable: true },
				})
				await os.login(user)
				os.User.PushSubscription.addEventListener("change", () => refresh(os))
				os.Notifications.addEventListener("permissionChange", () => refresh(os))
				refresh(os)
				resolve(os)
			} catch (e) {
				fail(e)
			}
		})
		const script = document.createElement("script")
		script.src = SDK_URL
		script.defer = true
		script.onerror = () => fail(new Error("OneSignal SDK did not load"))
		document.head.appendChild(script)
	})
	return started
}

/** Ask for permission (must run from a tap) and subscribe this device. */
export async function enablePush(): Promise<PushState> {
	const os = await started
	if (!os) return pushState.value
	await os.User.PushSubscription.optIn()
	refresh(os)
	return pushState.value
}

export async function disablePush(): Promise<void> {
	const os = await started
	if (!os) return
	await os.User.PushSubscription.optOut()
	refresh(os)
}

/** Unlink this device from the user before signing out, so their pushes stop arriving here. */
export async function logoutPush(): Promise<void> {
	if (!started) return
	const os = await Promise.race([started, new Promise<null>((r) => setTimeout(() => r(null), 3000))])
	if (!os) return
	try {
		await Promise.race([os.logout(), new Promise((r) => setTimeout(r, 3000))])
	} catch {
		/* signing out must never be blocked by push */
	}
}
