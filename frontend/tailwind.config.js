/**
 * BB Helpdesk design tokens.
 * Neutral "ink" greys (slate-based) for a calm, Linear/Notion-like surface, one brand blue for
 * primary actions, and semantic colours used only by status/priority badges.
 */
/** @type {import('tailwindcss').Config} */
export default {
	content: ["./index.html", "./src/**/*.{vue,ts}"],
	theme: {
		extend: {
			colors: {
				brand: {
					50: "#eff5ff", 100: "#dbe8fe", 200: "#bfd6fe", 300: "#93bbfd", 400: "#609afa",
					500: "#3b7bf6", 600: "#2563eb", 700: "#1d4fd8", 800: "#1e41af", 900: "#1e3a8a",
				},
				ink: {
					25: "#fcfcfd", 50: "#f8fafc", 100: "#f1f5f9", 200: "#e2e8f0", 300: "#cbd5e1", 400: "#94a3b8",
					500: "#64748b", 600: "#475569", 700: "#334155", 800: "#1e293b", 900: "#0f172a",
				},
			},
			fontFamily: {
				sans: ['"Inter Variable"', "Inter", "-apple-system", "system-ui", '"Segoe UI"', "Roboto", "sans-serif"],
			},
			fontSize: {
				"2xs": ["0.6875rem", { lineHeight: "1rem" }],
			},
			boxShadow: {
				card: "0 1px 2px rgba(15,23,42,.04), 0 1px 3px rgba(15,23,42,.04)",
				pop: "0 12px 32px -8px rgba(15,23,42,.18), 0 2px 6px rgba(15,23,42,.06)",
				ring: "0 0 0 4px rgba(37,99,235,.12)",
			},
			borderRadius: { xl: "0.75rem", "2xl": "1rem" },
			keyframes: {
				shimmer: { "100%": { transform: "translateX(100%)" } },
				"fade-up": { from: { opacity: "0", transform: "translateY(6px)" }, to: { opacity: "1", transform: "none" } },
				"scale-in": { from: { opacity: "0", transform: "scale(.96)" }, to: { opacity: "1", transform: "none" } },
				"sheet-up": { from: { transform: "translateY(100%)" }, to: { transform: "none" } },
				wave: {
					"0%, 100%": { transform: "rotate(0)" },
					"20%": { transform: "rotate(-12deg) scale(1.15)" },
					"40%": { transform: "rotate(10deg) scale(1.15)" },
					"60%": { transform: "rotate(-6deg)" },
				},
				pulse_ring: { "0%": { boxShadow: "0 0 0 0 rgba(220,38,38,.35)" }, "100%": { boxShadow: "0 0 0 12px rgba(220,38,38,0)" } },
			},
			animation: {
				shimmer: "shimmer 1.4s infinite",
				"fade-up": "fade-up .25s ease-out both",
				"scale-in": "scale-in .18s ease-out both",
				"sheet-up": "sheet-up .24s cubic-bezier(.2,.8,.2,1) both",
				"pulse-ring": "pulse_ring 1.4s ease-out infinite",
			},
		},
	},
	plugins: [],
}
