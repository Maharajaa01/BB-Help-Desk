<script setup lang="ts">
import { Compass } from "lucide-vue-next"

import AppButton from "@/components/ui/AppButton.vue"
import EmptyState from "@/components/ui/EmptyState.vue"
</script>

<template>
	<div class="card">
		<EmptyState :icon="Compass" title="Page not found" body="The page you were looking for doesn't exist.">
			<RouterLink :to="{ name: 'home' }" custom v-slot="{ navigate }">
				<AppButton variant="secondary" @click="navigate">Go home</AppButton>
			</RouterLink>
		</EmptyState>
	</div>
</template>
