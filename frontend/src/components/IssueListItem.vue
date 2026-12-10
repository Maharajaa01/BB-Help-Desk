<script setup lang="ts">
import { Clock, Lock } from "lucide-vue-next"

import type { IssueRow } from "@/api/types"
import { appIcon } from "@/lib/apps"
import { timeAgo } from "@/lib/format"

import ProjectChip from "./ProjectChip.vue"
import PriorityBadge from "./ui/PriorityBadge.vue"
import StatusBadge from "./ui/StatusBadge.vue"

defineProps<{ issue: IssueRow; management?: boolean; showReporter?: boolean }>()
</script>

<template>
	<RouterLink
		:to="{ name: 'issue', params: { name: issue.name } }"
		class="group block px-4 py-3.5 transition hover:bg-ink-50 sm:px-5"
	>
		<div class="flex items-start justify-between gap-3">
			<div class="min-w-0 flex-1">
				<div class="flex items-center gap-2 text-xs text-ink-500">
					<span class="font-mono">{{ issue.name }}</span>
					<span aria-hidden="true">·</span>
					<template v-if="issue.app_name">
						<span class="inline-flex min-w-0 items-center gap-1 truncate text-indigo-700">
							<component :is="appIcon(issue.app_name)" class="h-3 w-3 shrink-0" aria-hidden="true" />{{ issue.app_name }} · {{ issue.request_type }}
						</span>
					</template>
					<template v-else>
						<span>{{ issue.issue_type }}</span>
						<Lock v-if="issue.visibility !== 'Management Team'" class="h-3 w-3 text-ink-400" aria-label="MD only" />
					</template>
				</div>
				<p class="mt-1 truncate text-[14px] font-medium text-ink-900 group-hover:text-brand-700">{{ issue.subject }}</p>
				<div class="mt-2 flex flex-wrap items-center gap-1.5">
					<StatusBadge :status="issue.status" :management="management" />
					<PriorityBadge :priority="issue.priority" hide-normal />
					<span
						v-if="issue.is_overdue"
						class="inline-flex items-center gap-1 rounded-full bg-red-50 px-2 py-0.5 text-xs font-medium text-red-700 ring-1 ring-inset ring-red-200"
					>
						<Clock class="h-3 w-3" /> Overdue
					</span>
					<ProjectChip v-if="issue.project" :name="issue.project" :label="issue.project_name" />
				</div>
			</div>
			<div class="shrink-0 text-right text-xs text-ink-500">
				<p>{{ timeAgo(issue.creation) }}</p>
				<p v-if="showReporter && issue.employee_name" class="mt-1 max-w-[9rem] truncate text-ink-600">
					{{ issue.employee_name }}
				</p>
			</div>
		</div>
	</RouterLink>
</template>
