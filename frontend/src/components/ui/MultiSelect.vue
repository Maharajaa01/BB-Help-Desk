<script setup lang="ts">
import { Check, ChevronDown, Loader2, Search, X } from "lucide-vue-next"
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from "vue"

export interface MultiOption {
	value: string
	label: string
	hint?: string | null
}

const props = withDefaults(
	defineProps<{
		options: MultiOption[]
		placeholder?: string
		searchPlaceholder?: string
		emptyText?: string
		loading?: boolean
		/** used for aria labels and the "N selected" summary, e.g. "department" */
		noun?: string
	}>(),
	{ placeholder: "Choose…", searchPlaceholder: "Search", emptyText: "Nothing found", loading: false, noun: "item" },
)
const model = defineModel<string[]>({ required: true })

const root = ref<HTMLElement>()
const searchEl = ref<HTMLInputElement>()
const open = ref(false)
const query = ref("")
const active = ref(0)
const uid = `ms-${Math.random().toString(36).slice(2, 8)}`

const labels = computed(() => new Map(props.options.map((o) => [o.value, o.label])))
const selected = computed(() => new Set(model.value))
const shown = computed(() => {
	const q = query.value.trim().toLowerCase()
	if (!q) return props.options
	return props.options.filter((o) => o.label.toLowerCase().includes(q) || (o.hint ?? "").toLowerCase().includes(q) || o.value.toLowerCase().includes(q))
})
const allShownSelected = computed(() => shown.value.length > 0 && shown.value.every((o) => selected.value.has(o.value)))
const plural = (n: number) => `${n} ${props.noun}${n === 1 ? "" : "s"}`

watch(query, () => (active.value = 0))

function toggle(v: string) {
	model.value = selected.value.has(v) ? model.value.filter((x) => x !== v) : [...model.value, v]
}
function toggleAllShown() {
	const vals = shown.value.map((o) => o.value)
	model.value = allShownSelected.value
		? model.value.filter((v) => !vals.includes(v))
		: [...model.value, ...vals.filter((v) => !selected.value.has(v))]
}
async function show() {
	open.value = true
	await nextTick()
	searchEl.value?.focus()
}
function hide() {
	open.value = false
	query.value = ""
}
function onKey(e: KeyboardEvent) {
	if (e.key === "Escape") {
		e.preventDefault()
		hide()
	} else if (e.key === "ArrowDown") {
		e.preventDefault()
		active.value = Math.min(active.value + 1, shown.value.length - 1)
		scrollActive()
	} else if (e.key === "ArrowUp") {
		e.preventDefault()
		active.value = Math.max(active.value - 1, 0)
		scrollActive()
	} else if (e.key === "Enter") {
		e.preventDefault()
		const o = shown.value[active.value]
		if (o) toggle(o.value)
	}
}
function scrollActive() {
	nextTick(() => document.getElementById(`${uid}-${active.value}`)?.scrollIntoView({ block: "nearest" }))
}
function onOutside(e: PointerEvent) {
	if (open.value && root.value && !root.value.contains(e.target as Node)) hide()
}
onMounted(() => document.addEventListener("pointerdown", onOutside))
onBeforeUnmount(() => document.removeEventListener("pointerdown", onOutside))
</script>

<template>
	<div ref="root" class="relative space-y-2">
		<div v-if="model.length" class="flex flex-wrap gap-1.5">
			<span v-for="v in model" :key="v" class="inline-flex max-w-full items-center gap-1 rounded-full bg-brand-50 py-1 pl-3 pr-1 text-[13px] text-brand-800">
				<span class="truncate">{{ labels.get(v) ?? v }}</span>
				<button type="button" class="rounded-full p-0.5 hover:bg-brand-100" :aria-label="`Remove ${labels.get(v) ?? v}`" @click="toggle(v)"><X class="h-3.5 w-3.5" /></button>
			</span>
			<button type="button" class="px-1.5 text-[12px] font-medium text-ink-500 underline-offset-2 hover:text-ink-700 hover:underline" @click="model = []">Clear all</button>
		</div>

		<button
			v-if="!open"
			type="button"
			class="input flex items-center justify-between text-left"
			:aria-expanded="false"
			:aria-controls="`${uid}-list`"
			@click="show"
		>
			<span :class="model.length ? 'text-ink-800' : 'text-ink-400'">{{ model.length ? `${plural(model.length)} selected — add more` : placeholder }}</span>
			<ChevronDown class="h-4 w-4 text-ink-400" aria-hidden="true" />
		</button>

		<div v-else class="overflow-hidden rounded-xl border border-brand-300 bg-white shadow-lg ring-4 ring-brand-50">
			<div class="flex items-center gap-2 border-b border-ink-100 px-3">
				<Search class="h-4 w-4 shrink-0 text-ink-400" aria-hidden="true" />
				<input
					ref="searchEl"
					v-model="query"
					class="w-full border-0 bg-transparent py-2.5 text-[14px] outline-none focus:ring-0"
					:placeholder="searchPlaceholder"
					role="combobox"
					:aria-expanded="true"
					:aria-controls="`${uid}-list`"
					:aria-activedescendant="shown.length ? `${uid}-${active}` : undefined"
					@keydown="onKey"
				/>
				<button type="button" class="rounded p-1 text-ink-500 hover:bg-ink-100" aria-label="Close list" @click="hide"><X class="h-4 w-4" /></button>
			</div>
			<div v-if="shown.length" class="flex items-center justify-between border-b border-ink-100 px-3 py-1.5 text-[12px] text-ink-500">
				<span>{{ shown.length }} shown · {{ model.length }} selected</span>
				<button type="button" class="font-medium text-brand-700 hover:underline" @click="toggleAllShown">{{ allShownSelected ? "Unselect shown" : "Select all shown" }}</button>
			</div>
			<div v-if="loading" class="flex items-center gap-2 px-3 py-4 text-[13px] text-ink-500"><Loader2 class="h-4 w-4 animate-spin" /> Loading…</div>
			<ul v-else-if="shown.length" :id="`${uid}-list`" role="listbox" aria-multiselectable="true" class="max-h-64 overflow-y-auto overscroll-contain py-1">
				<li
					v-for="(o, i) in shown"
					:id="`${uid}-${i}`"
					:key="o.value"
					role="option"
					:aria-selected="selected.has(o.value)"
					class="flex cursor-pointer items-center gap-3 px-3 py-2 text-[14px]"
					:class="i === active ? 'bg-ink-50' : ''"
					@mouseenter="active = i"
					@click="toggle(o.value)"
				>
					<span
						class="flex h-[18px] w-[18px] shrink-0 items-center justify-center rounded border"
						:class="selected.has(o.value) ? 'border-brand-600 bg-brand-600 text-white' : 'border-ink-300 bg-white'"
						aria-hidden="true"
					>
						<Check v-if="selected.has(o.value)" class="h-3 w-3" stroke-width="3" />
					</span>
					<span class="min-w-0 flex-1">
						<span class="block truncate text-ink-800">{{ o.label }}</span>
						<span v-if="o.hint" class="block truncate text-xs text-ink-500">{{ o.hint }}</span>
					</span>
				</li>
			</ul>
			<p v-else class="px-3 py-4 text-[13px] text-ink-500">{{ emptyText }}</p>
		</div>
	</div>
</template>
