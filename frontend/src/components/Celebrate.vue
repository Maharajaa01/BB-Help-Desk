<script setup lang="ts">
/** A short confetti burst (pure CSS, no library). Respects reduced-motion. */
import { onBeforeUnmount, ref, watch } from "vue"

const props = defineProps<{ show: boolean }>()
const emit = defineEmits<{ done: [] }>()
const COLORS = ["#2563eb", "#10b981", "#f59e0b", "#ef4444", "#8b5cf6", "#ec4899"]
const pieces = ref<{ id: number; style: Record<string, string> }[]>([])
let timer = 0

watch(
	() => props.show,
	(show) => {
		if (!show) return
		if (window.matchMedia?.("(prefers-reduced-motion: reduce)").matches) {
			emit("done")
			return
		}
		pieces.value = Array.from({ length: 70 }, (_, id) => {
			const angle = Math.random() * Math.PI * 2
			const dist = 120 + Math.random() * 260
			return {
				id,
				style: {
					"--x": `${Math.cos(angle) * dist}px`,
					"--y": `${Math.sin(angle) * dist - 140}px`,
					"--r": `${Math.random() * 720 - 360}deg`,
					background: COLORS[id % COLORS.length]!,
					animationDelay: `${Math.random() * 120}ms`,
					width: `${6 + Math.random() * 6}px`,
					height: `${8 + Math.random() * 8}px`,
				},
			}
		})
		window.clearTimeout(timer)
		timer = window.setTimeout(() => {
			pieces.value = []
			emit("done")
		}, 1700)
	},
)
onBeforeUnmount(() => window.clearTimeout(timer))
</script>

<template>
	<Teleport to="body">
		<div v-if="pieces.length" class="pointer-events-none fixed inset-0 z-[80] overflow-hidden" aria-hidden="true">
			<span v-for="p in pieces" :key="p.id" class="confetti" :style="p.style" />
		</div>
	</Teleport>
</template>

<style scoped>
.confetti {
	position: absolute;
	left: 50%;
	top: 55%;
	border-radius: 2px;
	opacity: 0;
	animation: burst 1.5s cubic-bezier(0.15, 0.7, 0.3, 1) forwards;
}
@keyframes burst {
	0% {
		opacity: 1;
		transform: translate(-50%, -50%) rotate(0);
	}
	70% {
		opacity: 1;
	}
	100% {
		opacity: 0;
		transform: translate(calc(-50% + var(--x)), calc(-50% + var(--y) + 220px)) rotate(var(--r));
	}
}
</style>
