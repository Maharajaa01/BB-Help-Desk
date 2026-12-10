import { BarChart3, Boxes, CalendarCheck, GraduationCap, LifeBuoy, Smartphone, Wallet } from "lucide-vue-next"
import type { Component } from "vue"

/** Apps staff can raise an app issue / feature request for (the server sends the list in boot.options.apps). */
const ICONS: Record<string, Component> = {
	"Help Desk": LifeBuoy,
	"Staff Performance Manager": BarChart3,
	"Student Performance Manager": GraduationCap,
	Inventory: Boxes,
	"Attendance Manager": CalendarCheck,
	"Student Fee Management": Wallet,
}

export const appIcon = (app: string | null | undefined): Component => (app && ICONS[app]) || Smartphone
