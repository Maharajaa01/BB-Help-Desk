import { defineStore } from "pinia"

import { projectOptions } from "@/api/projects"
import type { ProjectOption } from "@/api/types"

import { useSession } from "./session"

/** Active projects for the "Project (optional)" pickers. Seeded from boot, refreshed after edits. */
export const useProjects = defineStore("projects", {
	state: () => ({ fetched: null as ProjectOption[] | null, loading: false }),
	getters: {
		options(s): ProjectOption[] {
			return s.fetched ?? useSession().boot?.options?.projects ?? []
		},
	},
	actions: {
		async refresh() {
			this.loading = true
			try {
				this.fetched = await projectOptions()
			} catch {
				// keep what we had; the picker still works with the boot list
			} finally {
				this.loading = false
			}
		},
		label(name: string | null | undefined): string {
			return (name && this.options.find((p) => p.name === name)?.project_name) || name || ""
		},
	},
})
