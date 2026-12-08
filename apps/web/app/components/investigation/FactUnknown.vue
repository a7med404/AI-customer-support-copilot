<script setup lang="ts">
import type { FactReason, FactSource, FactStatus } from '~~/types/aliases'

/**
 * A fact that isn't verified, and why. Never blank, never zero: "no record" (the service
 * answered), "not looked up" (nothing to ask with) and "unavailable" (the service failed) each
 * read differently, so an unknown is never mistaken for a "no".
 */
const props = defineProps<{
  status: Exclude<FactStatus, 'verified'>
  source: FactSource
  reason?: FactReason | null
  retrievedAt?: string | null
  /** What "no record" means for this fact, e.g. "No booking with this reference." */
  notFound: string
}>()

const ICONS: Record<Exclude<FactStatus, 'verified'>, string> = {
  not_found: 'i-lucide-search-x',
  not_looked_up: 'i-lucide-circle-dashed',
  unavailable: 'i-lucide-cloud-off',
}

const explanation = computed(() =>
  props.status === 'not_found' || !props.reason ? props.notFound : FACT_REASON_LABELS[props.reason],
)
</script>

<template>
  <div class="flex gap-2.5 text-sm">
    <UIcon
      :name="ICONS[props.status]"
      class="mt-0.5 size-4 shrink-0 text-muted"
      aria-hidden="true"
    />
    <div>
      <p class="font-medium text-highlighted">
        {{ FACT_STATUS_LABELS[props.status] }}
      </p>
      <p class="text-muted">
        {{ explanation }}
      </p>
      <p class="mt-1 text-xs text-muted">
        {{ FACT_SOURCE_LABELS[props.source] }}<template v-if="props.retrievedAt">
          · answered <NuxtTime
            :datetime="props.retrievedAt"
            locale="en-GB" date-style="medium" time-style="short"
          />
        </template>
      </p>
    </div>
  </div>
</template>
