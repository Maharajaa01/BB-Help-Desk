<script setup lang="ts">
/**
 * Walking round on the street map: a girl in a kurta and dupatta walking, side view facing right.
 * Legs and arms swing and she bobs a little with each step. ``still``: no motion.
 */
withDefaults(defineProps<{ still?: boolean; kurta?: string; dupatta?: string }>(), {
	kurta: "#8b5cf6",
	dupatta: "#f472b6",
})
</script>

<template>
	<svg class="walker block h-full w-full overflow-visible" :class="!still && 'moving'" viewBox="0 0 40 84" aria-hidden="true">
		<ellipse cx="20" cy="81" rx="11" ry="2.6" fill="#000" opacity=".18" />
		<!-- back arm and leg (darker) -->
		<g class="leg back" style="transform-origin: 20px 48px">
			<path d="M18 47 L18.5 74 L21.5 74 L22.5 47 Z" fill="#e2e8f0" />
			<path d="M17.5 73.5 L24.5 73.5 Q25.5 76.5 23.5 77 L17.5 77 Z" fill="#78350f" />
		</g>
		<g class="arm back" style="transform-origin: 20px 24px">
			<path d="M18.5 24 L18 40" stroke="#b07a4f" stroke-width="3.2" stroke-linecap="round" />
		</g>
		<g class="bob">
			<!-- kurta -->
			<path d="M14 24 Q20 19 26 24 L28.5 52 Q20 55 11.5 52 Z" :fill="kurta" />
			<path d="M12 50 Q20 53 28 50" stroke="#fff" stroke-width=".8" opacity=".5" fill="none" />
			<!-- dupatta over the shoulder -->
			<path d="M14 23 Q22 30 27 24 L28 34 Q21 38 13 30 Z" :fill="dupatta" opacity=".95" />
			<path d="M13 26 Q8 34 10 44" :stroke="dupatta" stroke-width="3" stroke-linecap="round" fill="none" />
			<!-- head, hair and plait -->
			<rect x="18.3" y="17" width="3.4" height="4" fill="#b07a4f" />
			<circle cx="20.5" cy="12" r="6" fill="#b07a4f" />
			<path d="M14.5 12 Q14 5 21 5 Q27 5.5 26.5 10 Q22.5 8.5 18 10 Q16.5 13 17 18 Q14 16 14.5 12 Z" fill="#1c1917" />
			<path d="M15.2 15 Q12.5 22 13.5 32" stroke="#1c1917" stroke-width="2.4" stroke-linecap="round" fill="none" />
			<circle cx="24.6" cy="12.8" r=".85" fill="#1c1917" />
			<circle cx="25.4" cy="10" r=".6" fill="#dc2626" />
		</g>
		<!-- front leg and arm -->
		<g class="leg front" style="transform-origin: 20px 48px">
			<path d="M17.5 47 L18 74 L21 74 L22 47 Z" fill="#f8fafc" />
			<path d="M17 73.5 L24 73.5 Q25 76.5 23 77 L17 77 Z" fill="#92400e" />
		</g>
		<g class="arm front" style="transform-origin: 20px 24px">
			<path d="M21 24 L21.5 40" stroke="#c68a5a" stroke-width="3.2" stroke-linecap="round" />
		</g>
	</svg>
</template>

<style scoped>
.moving .leg.front,
.moving .arm.back {
	animation: swing 0.9s ease-in-out infinite alternate;
}
.moving .leg.back,
.moving .arm.front {
	animation: swing 0.9s ease-in-out infinite alternate-reverse;
}
.moving .bob {
	animation: bob 0.45s ease-in-out infinite alternate;
}
@keyframes swing {
	from {
		transform: rotate(-22deg);
	}
	to {
		transform: rotate(22deg);
	}
}
@keyframes bob {
	from {
		transform: translateY(0);
	}
	to {
		transform: translateY(-1px);
	}
}
@media (prefers-reduced-motion: reduce) {
	.moving * {
		animation: none !important;
	}
}
</style>
