import { defineStore } from "pinia"

export interface ConfirmOptions {
	title: string
	body?: string
	confirmLabel?: string
	cancelLabel?: string
	tone?: "primary" | "danger"
}

/** Promise-based confirmation dialog (replaces window.confirm). */
export const useConfirm = defineStore("confirm", {
	state: () => ({ open: false, options: { title: "" } as ConfirmOptions, resolver: null as ((ok: boolean) => void) | null }),
	actions: {
		ask(options: ConfirmOptions): Promise<boolean> {
			this.resolver?.(false)
			this.options = options
			this.open = true
			return new Promise((resolve) => (this.resolver = resolve))
		},
		settle(ok: boolean) {
			this.open = false
			this.resolver?.(ok)
			this.resolver = null
		},
	},
})
