<script setup lang="ts">
/** "Project (optional)": pick an active project or none. Mapping to a project is never required. */
import { computed, onMounted } from "vue"

import { useProjects } from "@/stores/projects"

const props = defineProps<{ id?: string; label?: string; hint?: string; current?: { name: string; project_name: string | null } | null }>()
const model = defineModel<string>({ required: true })
const projects = useProjects()
onMounted(() => projects.refresh())

/** a record's existing project stays selectable even when it is no longer active */
const options = computed(() => {
	const list = projects.options
	const c = props.current
	return c && !list.some((p) => p.name === c.name) ? [{ name: c.name, project_name: c.project_name || c.name }, ...list] : list
})
</script>

<template>
	<div>
		<label :for="id ?? 'project'" class="label">
			{{ label ?? "Project" }} <span class="font-normal text-ink-400">(optional)</span>
		</label>
		<select :id="id ?? 'project'" v-model="model" class="input">
			<option value="">No project</option>
			<option v-for="p in options" :key="p.name" :value="p.name">{{ p.project_name }}</option>
		</select>
		<p v-if="hint" class="mt-1 text-xs text-ink-500">{{ hint }}</p>
	</div>
</template>
