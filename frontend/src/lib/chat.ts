import type { Attachment } from "@/api/types"

import { LOCALE, parseDate, time12 } from "./format"

/** One bubble in a chat. `tone` decides its colour; `badge` is a small label next to the name. */
export interface ChatMessage {
	kind: "message"
	id: string
	at: string
	mine: boolean
	author: string
	badge?: string
	tone?: "internal" | "solution" | "management"
	text: string | null
	attachments: Attachment[]
}

/** A centred system line ("Priya closed this issue"), optionally with a quoted note. */
export interface ChatEvent {
	kind: "event"
	id: string
	at: string
	text: string
	note?: string | null
	tone?: "closed" | "reopened"
}

export type ChatItem = ChatMessage | ChatEvent

export const timeOf = (value: string) => parseDate(value)?.getTime() ?? 0

export function sortItems(items: ChatItem[]): ChatItem[] {
	return [...items].sort((a, b) => timeOf(a.at) - timeOf(b.at))
}

export function dayLabel(value: string, now = new Date()): string {
	const d = parseDate(value)
	if (!d) return ""
	const day = (x: Date) => new Date(x.getFullYear(), x.getMonth(), x.getDate()).getTime()
	const diff = Math.round((day(now) - day(d)) / 86_400_000)
	if (diff === 0) return "Today"
	if (diff === 1) return "Yesterday"
	if (diff < 7) return d.toLocaleDateString(LOCALE, { weekday: "long" })
	return d.toLocaleDateString(LOCALE, {
		day: "numeric",
		month: "short",
		year: d.getFullYear() === now.getFullYear() ? undefined : "numeric",
	})
}

export function clockTime(value: string): string {
	const d = parseDate(value)
	return d ? time12(d) : ""
}
