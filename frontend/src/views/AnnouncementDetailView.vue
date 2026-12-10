<script setup lang="ts">
import { Archive, ArchiveRestore, ArrowLeft, BarChart3, CheckCircle2, FileQuestion, Pencil, Pin, Send, Siren, Trash2 } from "lucide-vue-next"
import { onMounted, ref } from "vue"
import { useRouter } from "vue-router"

import { ApiError } from "@/api/client"
import { acknowledgeAnnouncement, archiveAnnouncement, deleteAnnouncementDraft, getAnnouncement, publishAnnouncement } from "@/api/engagement"
import type { AnnouncementDetail } from "@/api/engagement"
import AttachmentGallery from "@/components/AttachmentGallery.vue"
import AppButton from "@/components/ui/AppButton.vue"
import EmptyState from "@/components/ui/EmptyState.vue"
import SkeletonBlock from "@/components/ui/SkeletonBlock.vue"
import { formatDateTime } from "@/lib/format"
import { PRIORITY_TONE } from "@/lib/engagement"
import { useConfirm } from "@/stores/confirm"
import { useSession } from "@/stores/session"
import { useToasts } from "@/stores/toast"

const props = defineProps<{ name: string }>()
const router = useRouter()
const session = useSession()
const toasts = useToasts()
const confirm = useConfirm()
const a = ref<AnnouncementDetail | null>(null)
const error = ref<ApiError | null>(null)
const busy = ref(false)

async function load() {
	try {
		a.value = await getAnnouncement(props.name)
		error.value = null
		// opening it records "viewed": refresh the banner list
		if (session.boot?.pending_announcements) {
			session.boot.pending_announcements = session.boot.pending_announcements.filter(
				(p) => p.name !== props.name || (p.require_acknowledgement && !a.value?.acknowledged),
			)
		}
	} catch (e) {
		error.value = e instanceof ApiError ? e : new ApiError((e as Error).message)
	}
}
onMounted(load)

async function act(fn: () => Promise<unknown>, ok: string) {
	busy.value = true
	try {
		await fn()
		toasts.success(ok)
		await load()
	} catch (e) {
		toasts.error("That didn't work", (e as Error).message)
	} finally {
		busy.value = false
	}
}
async function ack() {
	await act(() => acknowledgeAnnouncement(props.name), "Thank you for confirming")
	if (session.boot?.pending_announcements) session.boot.pending_announcements = session.boot.pending_announcements.filter((p) => p.name !== props.name)
}
async function publish() {
	if (!(await confirm.ask({ title: "Publish now?", body: "Everyone in the audience will be notified. The audience can't be changed afterwards.", confirmLabel: "Publish" }))) return
	await act(() => publishAnnouncement(props.name), "Announcement published")
}
async function archive(on: boolean) {
	await act(() => archiveAnnouncement(props.name, on), on ? "Archived" : "Restored")
}
async function remove() {
	if (!(await confirm.ask({ title: "Delete this draft?", confirmLabel: "Delete", tone: "danger" }))) return
	busy.value = true
	try {
		await deleteAnnouncementDraft(props.name)
		router.replace({ name: "announcement-manage" })
	} catch (e) {
		toasts.error("Could not delete", (e as Error).message)
		busy.value = false
	}
}
</script>

<template>
	<div class="mx-auto max-w-3xl">
		<RouterLink :to="{ name: 'announcements' }" class="hidden items-center gap-1 text-[13px] font-medium text-ink-500 hover:text-ink-800 lg:inline-flex">
			<ArrowLeft class="h-4 w-4" /> Announcements
		</RouterLink>
		<div v-if="error" class="card mt-4"><EmptyState :icon="FileQuestion" title="This announcement isn't available" body="It may have been removed, or it isn't addressed to you." /></div>
		<div v-else-if="!a" class="mt-4 space-y-4"><SkeletonBlock class="h-8 w-2/3" /><SkeletonBlock class="h-56" /></div>
		<template v-else>
			<article class="card mt-0 overflow-hidden lg:mt-4" :class="a.priority === 'Critical' && 'border-red-300'">
				<div v-if="a.priority === 'Critical'" class="flex items-center gap-2 bg-red-600 px-5 py-2.5 text-[13px] font-semibold text-white">
					<Siren class="h-4 w-4" /> Critical announcement
				</div>
				<div class="p-5 sm:p-7">
					<div class="flex flex-wrap items-center gap-2 text-xs">
						<span v-if="a.pinned" class="inline-flex items-center gap-1 font-medium text-brand-700"><Pin class="h-3 w-3" /> Pinned</span>
						<span v-if="a.priority === 'Important'" class="rounded-full px-2 py-0.5 font-medium ring-1 ring-inset" :class="PRIORITY_TONE.Important">Important</span>
						<span class="rounded-full bg-ink-100 px-2 py-0.5 text-ink-600">{{ a.category }}</span>
						<span v-if="a.status !== 'Published'" class="rounded-full bg-ink-900 px-2 py-0.5 font-medium text-white">{{ a.status }}</span>
					</div>
					<h1 class="mt-3 text-xl font-semibold leading-snug tracking-tight text-ink-900 sm:text-2xl">{{ a.title }}</h1>
					<p class="mt-1.5 text-[13px] text-ink-500">
						{{ a.author }}<template v-if="a.publish_date"> · {{ formatDateTime(a.publish_date) }}</template>
						<template v-if="a.expiry_date"> · until {{ formatDateTime(a.expiry_date) }}</template>
					</p>
					<div class="mt-5 whitespace-pre-wrap break-words text-[15px] leading-relaxed text-ink-800">{{ a.description }}</div>
					<AttachmentGallery v-if="a.attachments.length" class="mt-5" :attachments="a.attachments" />
				</div>

				<div v-if="a.require_acknowledgement && a.is_recipient" class="border-t border-ink-100 bg-ink-50/60 px-5 py-4 sm:px-7">
					<p v-if="a.acknowledged" class="flex items-center gap-2 text-[14px] font-medium text-emerald-700">
						<CheckCircle2 class="h-5 w-5" /> You acknowledged this on {{ formatDateTime(a.acknowledged_at) }}
					</p>
					<template v-else-if="a.can_acknowledge">
						<p class="mb-3 text-[13px] text-ink-600">Management needs every recipient to confirm they have read this.</p>
						<AppButton size="lg" block :loading="busy" class="sm:w-auto" @click="ack"><CheckCircle2 class="h-5 w-5" /> I Have Read and Understood</AppButton>
					</template>
				</div>
			</article>

			<section v-if="a.can_manage" class="card mt-4 p-4">
				<p class="mb-3 text-xs font-medium uppercase tracking-wide text-ink-500">Manage</p>
				<div v-if="a.stats && a.status !== 'Draft'" class="mb-4 grid grid-cols-3 gap-2 text-center">
					<RouterLink
						v-for="t in [
							{ value: a.stats.target, label: 'Audience', status: undefined },
							{ value: a.stats.viewed, label: `Viewed (${a.stats.view_percent}%)`, status: 'viewed' },
							{ value: a.stats.acknowledged, label: `Acknowledged (${a.stats.ack_percent}%)`, status: 'acknowledged' },
						]"
						:key="t.label"
						:to="{ name: 'announcement-report', query: { announcement: a.name, ack_status: t.status } }"
						class="rounded-xl bg-ink-50 p-3 transition hover:bg-ink-100"
						:title="`Show ${t.label.toLowerCase()} in the report`"
					>
						<p class="text-lg font-semibold tabular-nums text-ink-900">{{ t.value }}</p><p class="text-xs text-ink-500">{{ t.label }}</p>
					</RouterLink>
				</div>
				<p class="mb-3 text-[13px] text-ink-500">
					Audience: {{ a.target_audience }}<template v-if="a.selected_departments?.length"> · {{ a.selected_departments.join(", ") }}</template
					><template v-else-if="a.department"> · {{ a.department }}</template
					><template v-if="a.selected_employees?.length"> · {{ a.selected_employees.map((e) => e.employee_name).join(", ") }}</template>
				</p>
				<div class="flex flex-wrap gap-2">
					<AppButton v-if="a.status === 'Draft'" :loading="busy" @click="publish"><Send class="h-4 w-4" /> Publish</AppButton>
					<RouterLink v-if="a.status !== 'Archived'" :to="{ name: 'announcement-edit', params: { name: a.name } }" custom v-slot="{ navigate }">
						<AppButton variant="secondary" @click="navigate"><Pencil class="h-4 w-4" /> Edit</AppButton>
					</RouterLink>
					<RouterLink v-if="a.status !== 'Draft'" :to="{ name: 'announcement-report', query: { announcement: a.name } }" custom v-slot="{ navigate }">
						<AppButton variant="secondary" @click="navigate"><BarChart3 class="h-4 w-4" /> Who has read it</AppButton>
					</RouterLink>
					<AppButton v-if="a.status === 'Published' || a.status === 'Expired'" variant="ghost" :loading="busy" @click="archive(true)"><Archive class="h-4 w-4" /> Archive</AppButton>
					<AppButton v-if="a.status === 'Archived'" variant="ghost" :loading="busy" @click="archive(false)"><ArchiveRestore class="h-4 w-4" /> Restore</AppButton>
					<AppButton v-if="a.status === 'Draft'" variant="ghost" class="!text-red-600" @click="remove"><Trash2 class="h-4 w-4" /> Delete</AppButton>
				</div>
			</section>
		</template>
	</div>
</template>
