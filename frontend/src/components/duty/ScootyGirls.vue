<script setup lang="ts">
/**
 * Bike round on the street map: two girls on a scooty, side view facing right. Wheels turn,
 * the riders bob, the pillion's dupatta flutters and the exhaust puffs while it moves.
 * ``still`` draws it without motion (legend, reduced motion).
 */
defineProps<{ still?: boolean }>()
</script>

<template>
	<svg class="scooty block h-full w-full overflow-visible" :class="!still && 'moving'" viewBox="0 0 120 92" aria-hidden="true">
		<!-- shadow -->
		<ellipse cx="60" cy="86" rx="50" ry="4" fill="#000" opacity=".18" />
		<!-- exhaust -->
		<g class="puffs" fill="#cbd5e1">
			<circle class="puff p1" cx="8" cy="72" r="3" />
			<circle class="puff p2" cx="4" cy="68" r="2.4" />
		</g>
		<!-- speed lines -->
		<g class="lines" stroke="#fff" stroke-width="1.6" stroke-linecap="round" opacity=".75">
			<line x1="0" y1="40" x2="10" y2="40" />
			<line x1="2" y1="48" x2="12" y2="48" />
			<line x1="0" y1="56" x2="8" y2="56" />
		</g>

		<!-- wheels -->
		<g v-for="cx in [28, 94]" :key="cx">
			<circle :cx="cx" cy="74" r="11.5" fill="#1f2937" />
			<circle :cx="cx" cy="74" r="7" fill="#9ca3af" />
			<g class="spokes" stroke="#4b5563" stroke-width="1.6" :style="{ transformOrigin: `${cx}px 74px` }">
				<line :x1="cx - 6.5" y1="74" :x2="cx + 6.5" y2="74" />
				<line :x1="cx" y1="67.5" :x2="cx" y2="80.5" />
				<line :x1="cx - 4.6" y1="69.4" :x2="cx + 4.6" y2="78.6" />
				<line :x1="cx + 4.6" y1="69.4" :x2="cx - 4.6" y2="78.6" />
			</g>
			<circle :cx="cx" cy="74" r="2.2" fill="#e5e7eb" />
		</g>

		<g class="bob">
			<!-- scooty body -->
			<path d="M10 66 Q10 52 24 50 L62 50 Q64 58 62 64 L80 64 L84 40 Q85 33 90 31 L92 33 Q89 38 90 46 Q104 50 106 66 Q96 60 88 66 Z" fill="#ec4899" />
			<path d="M16 64 Q18 56 28 55 Q38 56 40 64 Z" fill="#be185d" />
			<path d="M62 64 L80 64 L80 68 L60 68 Z" fill="#6b7280" />
			<path d="M88 66 Q96 58 106 66 L104 62 Q96 56 88 62 Z" fill="#be185d" />
			<rect x="20" y="45" width="42" height="6" rx="3" fill="#111827" />
			<!-- handle, mirror, headlight -->
			<path d="M84 30 L96 26" stroke="#111827" stroke-width="3" stroke-linecap="round" />
			<path d="M92 27 L94 19" stroke="#6b7280" stroke-width="1.4" />
			<ellipse cx="94.5" cy="18" rx="2.6" ry="1.8" fill="#93c5fd" stroke="#6b7280" stroke-width=".8" />
			<ellipse cx="96" cy="44" rx="3" ry="4" fill="#fef9c3" stroke="#a16207" stroke-width=".8" />
			<path d="M10 58 L14 58" stroke="#ef4444" stroke-width="3" stroke-linecap="round" />

			<!-- pillion (behind): yellow kurta, plait, dupatta flowing back -->
			<path class="dupatta" d="M36 24 Q24 26 14 22 Q8 20 2 24 Q10 30 18 30 Q28 32 38 30 Z" fill="#f97316" opacity=".9" />
			<path d="M34 50 L36 28 Q38 21 45 21 Q50 22 50 30 L48 50 Z" fill="#facc15" />
			<path d="M38 50 Q46 46 54 50 L50 64 L46 64 L47 54 Q42 54 38 52 Z" fill="#fef3c7" />
			<path d="M46 63 L52 63 L52 66 L45 66 Z" fill="#7c2d12" />
			<path d="M46 30 Q54 36 60 36" stroke="#d6a26d" stroke-width="3.4" stroke-linecap="round" fill="none" />
			<circle cx="44" cy="13" r="6.5" fill="#d6a26d" />
			<path d="M37.5 13 Q37 5 44 5.5 Q51 6 50.5 11 Q46 9 41 11 Q39 14 39.5 20 Q36 17 37.5 13 Z" fill="#1c1917" />
			<path d="M38.5 16 Q35 24 36 32" stroke="#1c1917" stroke-width="2.6" stroke-linecap="round" fill="none" />
			<circle cx="48" cy="14" r=".9" fill="#1c1917" />
			<circle cx="49.6" cy="11.4" r=".7" fill="#dc2626" />

			<!-- rider (front): teal kurta, helmet, hands on the handle -->
			<path d="M50 50 L54 30 Q56 23 63 23 Q69 24 68 32 L66 50 Z" fill="#14b8a6" />
			<path d="M54 50 Q64 46 72 50 L74 64 L69 64 L68 54 Q60 54 54 52 Z" fill="#e0f2fe" />
			<path d="M69 63 L76 63 L76 66 L68 66 Z" fill="#7c2d12" />
			<path d="M64 30 Q74 30 85 30" stroke="#c68a5a" stroke-width="3.4" stroke-linecap="round" fill="none" />
			<circle cx="63" cy="14" r="6.5" fill="#c68a5a" />
			<path d="M55 14 Q55 4 64 4 Q72 4 72 13 L72 15 L56 15 Z" fill="#dc2626" />
			<path d="M64.5 8.5 Q71 8.5 72.5 13.5 L66 13.5 Z" fill="#bfdbfe" opacity=".85" />
			<path d="M56 15 Q54.5 19 56.5 22" stroke="#1c1917" stroke-width="2.4" stroke-linecap="round" fill="none" />
			<circle cx="67.5" cy="16.5" r=".9" fill="#1c1917" />
		</g>
	</svg>
</template>

<style scoped>
.spokes {
	transform-box: view-box;
}
.puffs,
.lines {
	opacity: 0;
}
.moving .spokes {
	animation: spin 0.5s linear infinite;
}
.moving .bob {
	animation: bob 0.6s ease-in-out infinite alternate;
}
.moving .dupatta {
	transform-box: fill-box;
	transform-origin: 100% 50%;
	animation: flutter 0.45s ease-in-out infinite alternate;
}
.moving .puffs {
	opacity: 1;
}
.moving .puff {
	transform-box: fill-box;
	transform-origin: center;
	animation: puff 1.1s ease-out infinite;
}
.moving .p2 {
	animation-delay: 0.55s;
}
.moving .lines {
	opacity: 0.75;
	animation: lines 0.5s linear infinite;
}
@keyframes spin {
	to {
		transform: rotate(360deg);
	}
}
@keyframes bob {
	to {
		transform: translateY(-1.2px);
	}
}
@keyframes flutter {
	from {
		transform: skewY(-4deg) scaleX(0.92);
	}
	to {
		transform: skewY(5deg) scaleX(1.05);
	}
}
@keyframes puff {
	from {
		transform: translateX(0) scale(0.6);
		opacity: 0.9;
	}
	to {
		transform: translateX(-8px) scale(1.6);
		opacity: 0;
	}
}
@keyframes lines {
	from {
		transform: translateX(4px);
	}
	to {
		transform: translateX(-4px);
	}
}
@media (prefers-reduced-motion: reduce) {
	.moving * {
		animation: none !important;
	}
}
</style>
