<script setup lang="ts">
/**
 * Small colourful drawings for the Duty street map: the shops and buildings along the street
 * (picked by the landmark's kind) and the bike / walking rounds. Plain inline SVG, so they stay
 * sharp at any size and need no image downloads.
 */
import { computed } from "vue"

const props = defineProps<{
	/** a landmark kind (Grocery, Juice, Tailor, Food, Dog House, Tuition, Hostel, House, Shop, Other) or "Scooty" / "Walking" */
	kind: string
	/** a landmark name, used to guess the picture when the kind is the generic "Shop" */
	label?: string
}>()

/** "Shop" is the default kind: recognise the common shops by name so old entries still get a picture */
const art = computed(() => {
	if (props.kind && props.kind !== "Shop") return props.kind
	const l = (props.label || "").toLowerCase()
	if (/grocer|kirana|provision|store/.test(l)) return "Grocery"
	if (/juice|fruit|tea|coffee/.test(l)) return "Juice"
	if (/tailor/.test(l)) return "Tailor"
	if (/idly|idli|dosa|hotel|tiffin|mess|food|bakery/.test(l)) return "Food"
	if (/dog/.test(l)) return "Dog House"
	return "Shop"
})

// awning stripes for the shop fronts: [first colour, second colour]
const AWNING: Record<string, [string, string]> = {
	Grocery: ["#16a34a", "#f0fdf4"],
	Juice: ["#f97316", "#fff7ed"],
	Tailor: ["#a855f7", "#faf5ff"],
	Food: ["#dc2626", "#fef9c3"],
	Shop: ["#0d9488", "#f0fdfa"],
	Other: ["#64748b", "#f8fafc"],
}
const awning = computed(() => AWNING[art.value] ?? AWNING.Shop!)
const isShop = computed(() => art.value in AWNING)
</script>

<template>
	<span class="inline-block">
		<!-- ============================================================ scooty: rider + pillion -->
		<svg v-if="kind === 'Scooty'" class="block h-full w-full" viewBox="0 0 48 36" aria-hidden="true">
			<!-- pillion (behind) -->
			<circle cx="17" cy="7" r="4.2" fill="#22c55e" stroke="#14532d" stroke-width="1" />
			<path d="M13.5 7 a3.6 3.6 0 0 1 7 0" fill="#86efac" />
			<path d="M14 11 h6 l1 8 h-8 z" fill="#f97316" stroke="#7c2d12" stroke-width=".8" />
			<!-- rider -->
			<circle cx="27" cy="6" r="4.4" fill="#facc15" stroke="#713f12" stroke-width="1" />
			<path d="M30 4.5 h2.5 v3 h-2.5 z" fill="#1e293b" opacity=".7" />
			<path d="M24 10 h6 l1.5 9 h-8.5 z" fill="#2563eb" stroke="#1e3a8a" stroke-width=".8" />
			<path d="M30 12 l7 2" stroke="#2563eb" stroke-width="2.2" stroke-linecap="round" />
			<!-- scooty body -->
			<path d="M6 25 q0-7 9-7 h12 l3 5 h6 l3-11 h3 l-2 13 q-1 3-4 3 h-26 q-4 0-4-3 z" fill="#ef4444" stroke="#7f1d1d" stroke-width="1" stroke-linejoin="round" />
			<rect x="13" y="17" width="15" height="3" rx="1.5" fill="#1e293b" />
			<path d="M39 12 l3-2" stroke="#1e293b" stroke-width="2" stroke-linecap="round" />
			<circle cx="42.5" cy="15" r="1.4" fill="#fde047" />
			<!-- wheels -->
			<circle cx="11" cy="29" r="5" fill="#1e293b" />
			<circle cx="11" cy="29" r="2" fill="#cbd5e1" />
			<circle cx="38" cy="29" r="5" fill="#1e293b" />
			<circle cx="38" cy="29" r="2" fill="#cbd5e1" />
		</svg>

		<!-- ============================================================ walking round: two people -->
		<svg v-else-if="kind === 'Walking'" class="block h-full w-full" viewBox="0 0 48 36" aria-hidden="true">
			<g stroke-linecap="round" stroke-linejoin="round">
				<circle cx="15" cy="6" r="4" fill="#fcd34d" stroke="#78350f" stroke-width="1" />
				<path d="M15 10 v11" stroke="#7c3aed" stroke-width="4" />
				<path d="M15 13 l-5 5 M15 13 l5 4" stroke="#7c3aed" stroke-width="2.4" />
				<path d="M15 21 l-5 11 M15 21 l5 11" stroke="#334155" stroke-width="2.6" />
				<circle cx="33" cy="6" r="4" fill="#fdba74" stroke="#7c2d12" stroke-width="1" />
				<path d="M33 10 v11" stroke="#0891b2" stroke-width="4" />
				<path d="M33 13 l-5 4 M33 13 l5 5" stroke="#0891b2" stroke-width="2.4" />
				<path d="M33 21 l-4 11 M33 21 l6 10" stroke="#334155" stroke-width="2.6" />
			</g>
		</svg>

		<!-- ============================================================ dog house, a dog watching -->
		<svg v-else-if="art === 'Dog House'" class="block h-full w-full" viewBox="0 0 64 56" aria-hidden="true">
			<rect x="0" y="47" width="64" height="9" rx="2" fill="#86efac" />
			<path d="M4 47 l3-4 l2 4 M54 47 l2-5 l3 5" stroke="#16a34a" stroke-width="1.5" fill="none" stroke-linecap="round" />
			<!-- kennel -->
			<path d="M10 24 L32 6 L54 24 Z" fill="#dc2626" stroke="#7f1d1d" stroke-width="1.5" stroke-linejoin="round" />
			<rect x="14" y="23" width="36" height="25" fill="#d97706" stroke="#78350f" stroke-width="1.5" />
			<path d="M14 30 h36 M14 37 h36 M14 44 h36" stroke="#b45309" stroke-width="1" />
			<path d="M22 48 v-12 a10 10 0 0 1 20 0 v12 z" fill="#3f2a14" />
			<!-- the dog peeking out, eyes to the side: watching the street -->
			<path d="M23 35 q-3 6 1 10 l3-2 z" fill="#92400e" />
			<path d="M41 35 q3 6 -1 10 l-3-2 z" fill="#92400e" />
			<ellipse cx="32" cy="40" rx="9" ry="8" fill="#f59e0b" stroke="#78350f" stroke-width="1" />
			<ellipse cx="32" cy="44" rx="5" ry="3.6" fill="#fde68a" />
			<circle cx="28.5" cy="38.5" r="2.3" fill="#fff" />
			<circle cx="35.5" cy="38.5" r="2.3" fill="#fff" />
			<circle cx="29.6" cy="38.5" r="1.2" fill="#111827" />
			<circle cx="36.6" cy="38.5" r="1.2" fill="#111827" />
			<ellipse cx="32" cy="42.3" rx="1.8" ry="1.3" fill="#111827" />
			<path d="M32 43.6 v1.4 M30.3 45.4 q1.7 1.2 3.4 0" stroke="#111827" stroke-width=".8" fill="none" stroke-linecap="round" />
			<!-- bowl and bone -->
			<path d="M50 46 h10 l-1.5 3 h-7 z" fill="#2563eb" />
			<path d="M3 51 h8" stroke="#f8fafc" stroke-width="2" stroke-linecap="round" />
			<circle cx="3" cy="50" r="1.3" fill="#f8fafc" /><circle cx="3" cy="52" r="1.3" fill="#f8fafc" />
			<circle cx="11" cy="50" r="1.3" fill="#f8fafc" /><circle cx="11" cy="52" r="1.3" fill="#f8fafc" />
		</svg>

		<!-- ============================================================ the tuition building -->
		<svg v-else-if="art === 'Tuition'" class="block h-full w-full" viewBox="0 0 64 56" aria-hidden="true">
			<rect x="6" y="14" width="52" height="40" fill="#dbeafe" stroke="#1e3a8a" stroke-width="1.5" />
			<path d="M3 15 L32 3 L61 15 Z" fill="#1d4ed8" stroke="#1e3a8a" stroke-width="1.5" stroke-linejoin="round" />
			<rect x="20" y="16" width="24" height="9" rx="1.5" fill="#1e293b" />
			<text x="32" y="23" text-anchor="middle" font-size="7" font-weight="800" fill="#facc15" font-family="system-ui, sans-serif">BB</text>
			<g fill="#93c5fd" stroke="#1e3a8a" stroke-width="1">
				<rect x="10" y="28" width="9" height="8" /><rect x="45" y="28" width="9" height="8" />
				<rect x="10" y="40" width="9" height="8" /><rect x="45" y="40" width="9" height="8" />
			</g>
			<path d="M14.5 28 v8 M10 32 h9 M49.5 28 v8 M45 32 h9" stroke="#1e3a8a" stroke-width=".7" />
			<path d="M25 54 v-15 a7 7 0 0 1 14 0 v15 z" fill="#92400e" stroke="#451a03" stroke-width="1" />
			<circle cx="36" cy="47" r=".9" fill="#fde047" />
			<!-- open book -->
			<path d="M24 31 q4-2 8 0 q4-2 8 0 v5 q-4-2-8 0 q-4-2-8 0 z" fill="#fff" stroke="#1e3a8a" stroke-width=".8" />
			<path d="M32 31 v5" stroke="#1e3a8a" stroke-width=".8" />
		</svg>

		<!-- ============================================================ hostel (PG) -->
		<svg v-else-if="art === 'Hostel'" class="block h-full w-full" viewBox="0 0 64 56" aria-hidden="true">
			<rect x="10" y="8" width="44" height="46" fill="#fde68a" stroke="#92400e" stroke-width="1.5" />
			<rect x="7" y="4" width="50" height="6" rx="1" fill="#b91c1c" />
			<rect x="23" y="12" width="18" height="8" rx="1.5" fill="#7c2d12" />
			<text x="32" y="18.5" text-anchor="middle" font-size="6.5" font-weight="800" fill="#fff" font-family="system-ui, sans-serif">PG</text>
			<g fill="#7dd3fc" stroke="#92400e" stroke-width=".9">
				<rect x="14" y="23" width="8" height="7" /><rect x="28" y="23" width="8" height="7" /><rect x="42" y="23" width="8" height="7" />
				<rect x="14" y="34" width="8" height="7" /><rect x="42" y="34" width="8" height="7" />
			</g>
			<rect x="27" y="34" width="10" height="5" fill="#f472b6" opacity=".9" />
			<path d="M27 34 h10 M30 39 v-3" stroke="#92400e" stroke-width=".6" />
			<path d="M27 54 v-9 h10 v9" fill="#92400e" />
			<path d="M14 47 h8 v7 h-8 z M42 47 h8 v7 h-8 z" fill="#7dd3fc" stroke="#92400e" stroke-width=".9" />
		</svg>

		<!-- ============================================================ a house -->
		<svg v-else-if="art === 'House'" class="block h-full w-full" viewBox="0 0 64 56" aria-hidden="true">
			<path d="M6 26 L32 6 L58 26 Z" fill="#f97316" stroke="#7c2d12" stroke-width="1.5" stroke-linejoin="round" />
			<rect x="12" y="25" width="40" height="29" fill="#fef3c7" stroke="#7c2d12" stroke-width="1.5" />
			<rect x="27" y="36" width="10" height="18" fill="#92400e" />
			<rect x="16" y="31" width="8" height="8" fill="#7dd3fc" stroke="#7c2d12" />
			<rect x="40" y="31" width="8" height="8" fill="#7dd3fc" stroke="#7c2d12" />
		</svg>

		<!-- ============================================================ shop fronts -->
		<svg v-else-if="isShop" class="block h-full w-full" viewBox="0 0 64 56" aria-hidden="true">
			<!-- building and signboard -->
			<rect x="5" y="8" width="54" height="46" fill="#fefce8" stroke="#334155" stroke-width="1.5" />
			<rect x="9" y="2" width="46" height="9" rx="2" :fill="awning[0]" stroke="#334155" stroke-width="1" />
			<circle v-for="i in 5" :key="`d${i}`" :cx="13 + i * 7" cy="6.5" r="1.3" fill="#fff" opacity=".85" />
			<!-- striped awning with a scalloped edge -->
			<rect v-for="i in 7" :key="`s${i}`" :x="5 + (i - 1) * 7.72" y="12" width="7.72" height="8" :fill="i % 2 ? awning[0] : awning[1]" />
			<circle v-for="i in 7" :key="`c${i}`" :cx="8.86 + (i - 1) * 7.72" cy="20" r="3.86" :fill="i % 2 ? awning[0] : awning[1]" />
			<rect x="5" y="12" width="54" height="8" fill="none" stroke="#334155" stroke-width="1" />

			<!-- grocery: crates of tomatoes, greens and onions, a sack of rice -->
			<g v-if="art === 'Grocery'">
				<path d="M44 33 q5-3 10 0 v16 h-10 z" fill="#e7d3a6" stroke="#78350f" stroke-width="1" />
				<path d="M45.5 36 q3.5-1.5 7 0" stroke="#78350f" stroke-width=".8" fill="none" />
				<ellipse cx="49" cy="33.5" rx="4" ry="1.4" fill="#fff" />
				<rect x="8" y="40" width="12" height="10" rx="1" fill="#b45309" stroke="#78350f" stroke-width="1" />
				<rect x="22" y="40" width="12" height="10" rx="1" fill="#b45309" stroke="#78350f" stroke-width="1" />
				<path d="M8 45 h12 M22 45 h12" stroke="#78350f" stroke-width=".8" />
				<circle cx="11" cy="38.5" r="2.4" fill="#ef4444" /><circle cx="15" cy="37.8" r="2.4" fill="#dc2626" /><circle cx="18.5" cy="38.8" r="2.2" fill="#ef4444" />
				<circle cx="25" cy="38" r="2.8" fill="#22c55e" /><circle cx="29" cy="37.4" r="2.8" fill="#16a34a" /><circle cx="32" cy="38.6" r="2.3" fill="#4ade80" />
				<circle cx="40" cy="48" r="2.4" fill="#a855f7" /><circle cx="37" cy="49" r="2" fill="#c084fc" />
				<rect x="8" y="25" width="34" height="9" rx="1" fill="#fde68a" stroke="#92400e" stroke-width=".8" />
				<rect x="10" y="26.5" width="5" height="6" fill="#f97316" /><rect x="17" y="26.5" width="5" height="6" fill="#3b82f6" /><rect x="24" y="26.5" width="5" height="6" fill="#ef4444" /><rect x="31" y="26.5" width="5" height="6" fill="#10b981" />
			</g>

			<!-- juice: a big glass of orange juice, oranges, a lemon -->
			<g v-else-if="art === 'Juice'">
				<rect x="6" y="44" width="52" height="10" fill="#fdba74" stroke="#9a3412" stroke-width="1" />
				<path d="M24 26 h14 l-2 18 h-10 z" fill="#fb923c" stroke="#9a3412" stroke-width="1" />
				<path d="M24.6 31 h12.8" stroke="#fed7aa" stroke-width="1.2" />
				<path d="M34 26 l5-7" stroke="#ec4899" stroke-width="1.8" stroke-linecap="round" />
				<circle cx="38" cy="26.5" r="3" fill="#facc15" stroke="#a16207" stroke-width=".8" />
				<path d="M38 23.5 v6 M35 26.5 h6" stroke="#a16207" stroke-width=".5" />
				<circle cx="13" cy="40" r="4" fill="#f97316" stroke="#9a3412" stroke-width=".8" />
				<circle cx="19" cy="41" r="3.4" fill="#fb923c" stroke="#9a3412" stroke-width=".8" />
				<path d="M13 36 q1.5-2 3-1" stroke="#16a34a" stroke-width="1.2" fill="none" />
				<circle cx="48" cy="40" r="3.5" fill="#a3e635" stroke="#4d7c0f" stroke-width=".8" />
				<circle cx="53" cy="41" r="3" fill="#bef264" stroke="#4d7c0f" stroke-width=".8" />
			</g>

			<!-- tailor: a dress on a dress form, a sewing machine, scissors and thread -->
			<g v-else-if="art === 'Tailor'">
				<path d="M15 25 q4 2 8 0 l1 4 q-1 3 1 7 l3 10 h-18 l3-10 q2-4 1-7 z" fill="#ec4899" stroke="#831843" stroke-width="1" stroke-linejoin="round" />
				<path d="M13.5 33 h11" stroke="#fbcfe8" stroke-width="1" />
				<path d="M19 46 v6 M15 52 h8" stroke="#475569" stroke-width="1.6" stroke-linecap="round" />
				<circle cx="19" cy="23.5" r="2" fill="#475569" />
				<rect x="30" y="46" width="26" height="4" rx="1" fill="#92400e" />
				<path d="M33 46 v-12 q0-3 3-3 h14 q3 0 3 3 v3 h-4 v9" fill="#1e293b" stroke="#0f172a" stroke-width="1" stroke-linejoin="round" />
				<rect x="47" y="40" width="2" height="5" fill="#cbd5e1" />
				<circle cx="38" cy="36" r="1.6" fill="#facc15" />
				<rect x="49" y="25" width="5" height="6" rx="1" fill="#3b82f6" stroke="#1e3a8a" stroke-width=".7" />
				<path d="M49 27 h5 M49 29 h5" stroke="#bfdbfe" stroke-width=".6" />
				<circle cx="40" cy="27" r="1.8" fill="none" stroke="#64748b" stroke-width="1" />
				<circle cx="44" cy="27" r="1.8" fill="none" stroke="#64748b" stroke-width="1" />
				<path d="M41 25.5 l4-4 M43 25.5 l-4-4" stroke="#64748b" stroke-width="1" />
				<path d="M28 25 q1 12 -2 20" stroke="#facc15" stroke-width="1.2" fill="none" stroke-dasharray="2 1.5" />
			</g>

			<!-- idly shop: steaming idlis on a banana leaf, a pot of sambar -->
			<g v-else-if="art === 'Food'">
				<rect x="6" y="44" width="52" height="10" fill="#fde68a" stroke="#92400e" stroke-width="1" />
				<ellipse cx="24" cy="41" rx="16" ry="4.5" fill="#22c55e" stroke="#15803d" stroke-width="1" />
				<path d="M9 41 h30" stroke="#15803d" stroke-width=".7" />
				<ellipse cx="17" cy="38.5" rx="4.6" ry="2.6" fill="#fff" stroke="#cbd5e1" stroke-width=".8" />
				<ellipse cx="25" cy="38.5" rx="4.6" ry="2.6" fill="#fff" stroke="#cbd5e1" stroke-width=".8" />
				<ellipse cx="21" cy="35.6" rx="4.6" ry="2.6" fill="#fff" stroke="#cbd5e1" stroke-width=".8" />
				<circle cx="33" cy="39" r="2.4" fill="#fef3c7" stroke="#a16207" stroke-width=".7" />
				<path d="M15 31 q-2-2 0-4 q2-2 0-4 M21 30 q-2-2 0-4 q2-2 0-4 M27 31 q-2-2 0-4 q2-2 0-4" stroke="#94a3b8" stroke-width="1" fill="none" stroke-linecap="round" />
				<path d="M42 32 h12 v8 q0 4-6 4 q-6 0-6-4 z" fill="#64748b" stroke="#334155" stroke-width="1" />
				<ellipse cx="48" cy="32" rx="6" ry="1.6" fill="#ea580c" />
				<path d="M40 33 h-2 M56 33 h2" stroke="#334155" stroke-width="1.4" stroke-linecap="round" />
			</g>

			<!-- any other shop: a counter and an open door -->
			<g v-else>
				<rect x="24" y="30" width="16" height="24" fill="#94a3b8" stroke="#334155" stroke-width="1" />
				<circle cx="37" cy="43" r="1" fill="#facc15" />
				<rect x="9" y="30" width="11" height="11" fill="#bae6fd" stroke="#334155" stroke-width="1" />
				<rect x="44" y="30" width="11" height="11" fill="#bae6fd" stroke="#334155" stroke-width="1" />
			</g>
		</svg>
	</span>
</template>
