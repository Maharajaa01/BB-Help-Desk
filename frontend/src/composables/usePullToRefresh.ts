import { onBeforeUnmount, onMounted, ref } from "vue"

const THRESHOLD = 70
const MAX = 110

/**
 * App-style pull-to-refresh on the page scroll (touch devices only).
 * `distance` drives the indicator; `refresh` is awaited while the spinner shows.
 */
export function usePullToRefresh(refresh: () => Promise<unknown>) {
	const distance = ref(0)
	const refreshing = ref(false)
	let startY: number | null = null

	function onStart(e: TouchEvent) {
		if (refreshing.value || window.scrollY > 0 || e.touches.length !== 1) return
		if ((e.target as HTMLElement).closest("[role=dialog], input, textarea, select")) return
		startY = e.touches[0]!.clientY
	}
	function onMove(e: TouchEvent) {
		if (startY === null) return
		const dy = e.touches[0]!.clientY - startY
		if (dy <= 0 || window.scrollY > 0) {
			distance.value = 0
			return
		}
		distance.value = Math.min(MAX, dy * 0.5)
	}
	async function onEnd() {
		if (startY === null) return
		startY = null
		if (distance.value >= THRESHOLD) {
			refreshing.value = true
			distance.value = 56
			try {
				await refresh()
			} finally {
				refreshing.value = false
				distance.value = 0
			}
		} else distance.value = 0
	}

	onMounted(() => {
		window.addEventListener("touchstart", onStart, { passive: true })
		window.addEventListener("touchmove", onMove, { passive: true })
		window.addEventListener("touchend", onEnd)
		window.addEventListener("touchcancel", onEnd)
	})
	onBeforeUnmount(() => {
		window.removeEventListener("touchstart", onStart)
		window.removeEventListener("touchmove", onMove)
		window.removeEventListener("touchend", onEnd)
		window.removeEventListener("touchcancel", onEnd)
	})

	return { distance, refreshing, threshold: THRESHOLD }
}
