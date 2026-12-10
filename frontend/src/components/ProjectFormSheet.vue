<script setup lang="ts">
/** Create or edit a project (Manager, Senior Manager, MD). */
import { ref, watch } from "vue"

import { createProject, PROJECT_STATUSES, updateProject } from "@/api/projects"
import type { Project, ProjectStatus } from "@/api/types"
import { useProjects } from "@/stores/projects"
import { useToasts } from "@/stores/toast"

import AppButton from "./ui/AppButton.vue"
import BottomSheet from "./ui/BottomSheet.vue"

const props = defineProps<{ open: boolean; project?: Project | null }>()
const emit = defineEmits<{ close: []; saved: [project: Project] }>()
const toasts = useToasts()
const projects = useProjects()

const form = ref({ project_name: "", description: "", start_date: "", end_date: "", status: "Active" as ProjectStatus })
const error = ref("")
const saving = ref(false)
watch(
	() => props.open,
	(open) => {
		if (!open) return
		const p = props.project
		form.value = {
			project_name: p?.project_name ?? "",
			description: p?.description ?? "",
			start_date: p?.start_date ?? "",
			end_date: p?.end_date ?? "",
			status: p?.status ?? "Active",
		}
		error.value = ""
	},
	{ immediate: true },
)

async function save() {
	error.value = form.value.project_name.trim() ? "" : "Give the project a name."
	if (error.value) return
	saving.value = true
	try {
		const data = {
			project_name: form.value.project_name.trim(),
			description: form.value.description.trim() || null,
			start_date: form.value.start_date || null,
			end_date: form.value.end_date || null,
		}
		const saved = props.project
			? await updateProject(props.project.name, { ...data, status: form.value.status })
			: await createProject(data)
		toasts.success(props.project ? "Project updated" : "Project created")
		projects.refresh()
		emit("saved", saved)
	} catch (e) {
		error.value = (e as Error).message
	} finally {
		saving.value = false
	}
}
</script>

<template>
	<BottomSheet :open="open" :title="project ? 'Edit project' : 'New project'" @close="emit('close')">
		<form class="space-y-3" novalidate @submit.prevent="save">
			<div>
				<label for="prj-name" class="label">Project name</label>
				<input id="prj-name" v-model="form.project_name" class="input" maxlength="140" placeholder="e.g. Science lab upgrade" autocomplete="off" />
			</div>
			<div>
				<label for="prj-desc" class="label">Description <span class="font-normal text-ink-400">(optional)</span></label>
				<textarea id="prj-desc" v-model="form.description" rows="3" maxlength="2000" class="input" placeholder="What is this project about?" />
			</div>
			<div class="grid grid-cols-2 gap-3">
				<div>
					<label for="prj-start" class="label">Start <span class="font-normal text-ink-400">(optional)</span></label>
					<input id="prj-start" v-model="form.start_date" type="date" class="input" />
				</div>
				<div>
					<label for="prj-end" class="label">Target end <span class="font-normal text-ink-400">(optional)</span></label>
					<input id="prj-end" v-model="form.end_date" type="date" class="input" />
				</div>
			</div>
			<div v-if="project">
				<label for="prj-status" class="label">Status</label>
				<select id="prj-status" v-model="form.status" class="input">
					<option v-for="s in PROJECT_STATUSES" :key="s" :value="s">{{ s }}</option>
				</select>
				<p class="mt-1 text-xs text-ink-500">Only active projects can be picked for new issues, ideas and tasks.</p>
			</div>
			<p v-if="error" class="text-[13px] text-red-600">{{ error }}</p>
			<AppButton type="submit" block size="lg" :loading="saving">{{ project ? "Save changes" : "Create project" }}</AppButton>
		</form>
	</BottomSheet>
</template>
