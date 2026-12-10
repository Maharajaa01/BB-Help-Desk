import { nextTick, onBeforeUnmount, onMounted, watch } from "vue"

/**
 * Keeps a chat page fresh and scrolled like a messenger:
 * - refreshes every `intervalMs` while the tab is visible, and right away when it comes back;
 * - jumps to the newest message on first load and after you send one;
 * - follows new messages only if you are already near the bottom (so reading history isn't interrupted).
 */
export function useLiveChat(refresh: () => Promise<unknown>, count: () => number, intervalMs = 8000) {
	let timer = 0
	let busy = false
	let first = true
	let follow = false

	const nearBottom = () => window.innerHeight + window.scrollY >= document.documentElement.scrollHeight - 200

	function scrollToEnd(smooth = true) {
		window.scrollTo({ top: document.documentElement.scrollHeight, behavior: smooth ? "smooth" : "auto" })
	}

	async function tick() {
		if (busy || document.visibilityState !== "visible") return
		busy = true
		try {
			await refresh()
		} catch {
			// a missed refresh is fine; the next tick tries again
		} finally {
			busy = false
		}
	}

	function onVisible() {
		if (document.visibilityState === "visible") tick()
	}

	watch(count, (n, old) => {
		if (!n) return
		const wasNear = follow || nearBottom()
		if (first || n > (old ?? 0)) {
			const instant = first
			first = false
			if (instant || wasNear) nextTick(() => scrollToEnd(!instant))
		}
		follow = false
	})

	onMounted(() => {
		timer = window.setInterval(tick, intervalMs)
		document.addEventListener("visibilitychange", onVisible)
	})
	onBeforeUnmount(() => {
		window.clearInterval(timer)
		document.removeEventListener("visibilitychange", onVisible)
	})

	/** Call after the user sends something: the next new message scrolls into view. */
	function followNext() {
		follow = true
	}

	return { scrollToEnd, followNext }
}
