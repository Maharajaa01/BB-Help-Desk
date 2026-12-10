<script setup lang="ts">
import { X } from "lucide-vue-next"
import { nextTick, onBeforeUnmount, ref, watch } from "vue"

const props = withDefaults(defineProps<{ open: boolean; title?: string; size?: "sm" | "md" | "lg" | "full"; dark?: boolean }>(), {
	size: "md",
})
const emit = defineEmits<{ close: [] }>()
const panel = ref<HTMLElement | null>(null)
let lastFocus: Element | null = null

function onKey(e: KeyboardEvent) {
	if (e.key === "Escape") emit("close")
}

watch(
	() => props.open,
	async (open) => {
		if (open) {
			lastFocus = document.activeElement
			document.addEventListener("keydown", onKey)
			document.body.style.overflow = "hidden"
			await nextTick()
			panel.value?.focus()
		} else {
			document.removeEventListener("keydown", onKey)
			document.body.style.overflow = ""
			;(lastFocus as HTMLElement | null)?.focus?.()
		}
	},
	{ immediate: true },
)
onBeforeUnmount(() => {
	document.removeEventListener("keydown", onKey)
	document.body.style.overflow = ""
})
</script>

<template>
	<Teleport to="body">
		<Transition
			enter-active-class="transition duration-150"
			enter-from-class="opacity-0"
			leave-active-class="transition duration-100"
			leave-to-class="opacity-0"
		>
			<div
				v-if="open"
				class="fixed inset-0 z-50 flex items-end justify-center p-0 sm:items-center sm:p-4"
				:class="dark ? 'bg-black/90' : 'bg-ink-900/40 backdrop-blur-[2px]'"
				@click.self="emit('close')"
			>
				<div
					ref="panel"
					tabindex="-1"
					role="dialog"
					aria-modal="true"
					:aria-label="title"
					class="relative max-h-[92dvh] w-full overflow-y-auto overscroll-contain outline-none"
					:class="[
						dark ? 'animate-scale-in' : 'animate-sheet-up rounded-t-3xl bg-white shadow-pop sm:animate-scale-in sm:rounded-2xl',
						{ sm: 'sm:max-w-sm', md: 'sm:max-w-lg', lg: 'sm:max-w-2xl', full: 'h-full sm:max-w-5xl' }[size],
					]"
				>
					<button
						v-if="dark"
						type="button"
						class="absolute right-3 top-3 z-10 rounded-full bg-white/10 p-2 text-white hover:bg-white/20"
						aria-label="Close"
						@click="emit('close')"
					>
						<X class="h-5 w-5" />
					</button>
					<slot />
				</div>
			</div>
		</Transition>
	</Teleport>
</template>
