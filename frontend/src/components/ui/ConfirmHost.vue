<script setup lang="ts">
import { storeToRefs } from "pinia"

import { useConfirm } from "@/stores/confirm"

import AppButton from "./AppButton.vue"
import ModalDialog from "./ModalDialog.vue"

const confirm = useConfirm()
const { open, options } = storeToRefs(confirm)
</script>

<template>
	<ModalDialog :open="open" :title="options.title" size="sm" @close="confirm.settle(false)">
		<div class="p-6 pb-[calc(env(safe-area-inset-bottom)+1.5rem)] sm:pb-6">
			<h2 class="text-[16px] font-semibold text-ink-900">{{ options.title }}</h2>
			<p v-if="options.body" class="mt-2 text-[14px] leading-relaxed text-ink-600">{{ options.body }}</p>
			<div class="mt-6 flex flex-col-reverse gap-2 sm:flex-row sm:justify-end">
				<AppButton variant="secondary" size="lg" class="sm:h-10 sm:text-[14px]" @click="confirm.settle(false)">{{ options.cancelLabel || "Cancel" }}</AppButton>
				<AppButton :variant="options.tone === 'danger' ? 'danger' : 'primary'" size="lg" class="sm:h-10 sm:text-[14px]" @click="confirm.settle(true)">
					{{ options.confirmLabel || "Confirm" }}
				</AppButton>
			</div>
		</div>
	</ModalDialog>
</template>
