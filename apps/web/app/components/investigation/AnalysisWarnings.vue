<script setup lang="ts">
import type { AnalysisWarning } from '~~/types/aliases'

/**
 * Every warning of the analysis, once, above the workspace: what to double-check before
 * replying. Warnings come from the AI's reading and from the investigation, so they don't sit
 * under any one source's plate. The title is the workspace's; the message is the backend's
 * specifics (which reference, which service).
 */
const props = defineProps<{ warnings: AnalysisWarning[] }>()
</script>

<template>
  <UAlert
    v-if="props.warnings.length"
    role="note"
    aria-label="Warnings"
    color="warning"
    variant="subtle"
    icon="i-lucide-triangle-alert"
    title="Check before replying"
  >
    <template #description>
      <ul class="mt-1 space-y-2">
        <li
          v-for="warning in props.warnings"
          :key="warning.code + warning.message"
        >
          <span class="font-semibold">{{ WARNING_TITLES[warning.code] }}.</span>
          {{ warning.message }}
        </li>
      </ul>
    </template>
  </UAlert>
</template>
