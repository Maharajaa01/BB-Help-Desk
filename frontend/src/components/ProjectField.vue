<script setup lang="ts">
/** The project of an existing issue / idea / task, with "Change" for people who may map it. */
import { FolderKanban } from "lucide-vue-next"
import { ref } from "vue"

import { setProjectLink } from "@/api/projects"
import type { ProjectLinkKind } from "@/api/projects"
import { useToasts } from "@/stores/toast"

import ProjectChip from "./ProjectChip.vue"
import ProjectSelect from "./ProjectSelect.vue"
import AppButton from "./ui/AppButton.vue"

const props = defineProps<{
	kind: ProjectLinkKind
	name: string
	project: { name: string; project_name: string | null } | null
	canEdit?: boolean
}>()
const emit = defineEmits<{ changed: [project: { name: string; project_name: string | null } | null] }>()
const toasts = useToasts()

const editing = ref(false)
const value = ref("")
const saving = ref(false)
function start() {
	value.value = props.project?.name ?? ""
	editing.value = true
}
async function save() {
	saving.value = true
	try {
		const res = await setProjectLink(props.kind, props.name, value.value || null)
		emit("changed", res.project ? { name: res.project, project_name: res.project_name } : null)
		toasts.success(res.project ? `Mapped to ${res.project_name ?? res.project}` : "Removed from the project")
		editing.value = false
	} catch (e) {
		toasts.error("Could not change the project", (e as Error).message)
	} finally {
		saving.value = false
	}
}
</script>

<template>
	<div v-if="project || canEdit">
		<div v-if="!editing" class="flex flex-wrap items-center gap-2">
			<ProjectChip v-if="project" :name="project.name" :label="project.project_name" link />
			<span v-else class="inline-flex items-center gap-1 text-[12px] text-ink-500"><FolderKanban class="h-3.5 w-3.5" /> No project</span>
			<button v-if="canEdit" type="button" class="text-[12px] font-medium text-brand-700 hover:underline" @click="start">
				{{ project ? "Change" : "Add to a project" }}
			</button>
		</div>
		<form v-else class="space-y-2" @submit.prevent="save">
			<ProjectSelect :id="`project-${kind}-${name}`" v-model="value" :current="project" />
			<div class="flex gap-2">
				<AppButton type="submit" size="sm" :loading="saving">Save</AppButton>
				<AppButton size="sm" variant="ghost" :disabled="saving" @click="editing = false">Cancel</AppButton>
			</div>
		</form>
	</div>
</template>
