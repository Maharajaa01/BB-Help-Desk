import { defineStore } from "pinia"

export type ToastTone = "success" | "error" | "info"
export interface Toast {
	id: number
	tone: ToastTone
	title: string
	body?: string
}

let seq = 0

export const useToasts = defineStore("toasts", {
	state: () => ({ items: [] as Toast[] }),
	actions: {
		push(tone: ToastTone, title: string, body?: string, ms = 4000) {
			const id = ++seq
			this.items.push({ id, tone, title, body })
			if (this.items.length > 3) this.items.shift()
			window.setTimeout(() => this.dismiss(id), ms)
		},
		success(title: string, body?: string) {
			this.push("success", title, body)
		},
		error(title: string, body?: string) {
			this.push("error", title, body, 6000)
		},
		dismiss(id: number) {
			this.items = this.items.filter((t) => t.id !== id)
		},
	},
})
