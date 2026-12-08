<script setup lang="ts">
import type { ClaimChecksSection, ClaimOutcome } from '~~/types/aliases'

/**
 * What the customer claims next to what the records show, as two separately labelled values,
 * with the backend's outcome. Nothing is compared here: the rules ran in the backend. A claim
 * that couldn't be checked is never shown as a mismatch.
 */
const props = defineProps<{ claims?: ClaimChecksSection | null }>()

const OUTCOME_BADGES: Record<ClaimOutcome, { icon: string, color: 'neutral' | 'warning' }> = {
  matches: { icon: 'i-lucide-check', color: 'neutral' },
  differs: { icon: 'i-lucide-not-equal', color: 'warning' },
  not_checkable: { icon: 'i-lucide-circle-help', color: 'neutral' },
}
</script>

<template>
  <WorkspaceSection
    title="Claims vs records"
    icon="i-lucide-scale"
    :source="props.claims ? 'rules' : undefined"
  >
    <UnavailableState
      v-if="!props.claims"
      message="Not part of this analysis."
    />

    <p
      v-else-if="!props.claims.checks.length"
      class="text-sm text-muted"
    >
      Nothing in the ticket to compare with the records.
    </p>

    <ul
      v-else
      class="divide-y divide-default"
      aria-label="Claim checks"
    >
      <li
        v-for="(check, index) in props.claims.checks"
        :key="`${check.field}-${index}`"
        class="py-3 first:pt-0 last:pb-0"
      >
        <div class="flex flex-wrap items-center justify-between gap-2">
          <span class="text-sm font-semibold text-highlighted">{{ CLAIM_FIELD_LABELS[check.field] }}</span>
          <UBadge
            :color="OUTCOME_BADGES[check.outcome].color"
            :variant="check.outcome === 'differs' ? 'subtle' : 'outline'"
            :icon="OUTCOME_BADGES[check.outcome].icon"
          >
            {{ CLAIM_OUTCOME_LABELS[check.outcome] }}
          </UBadge>
        </div>
        <dl class="mt-2 grid gap-x-4 gap-y-1 text-sm sm:grid-cols-[8rem_1fr]">
          <dt class="text-muted">
            Customer says
          </dt>
          <dd class="text-highlighted">
            {{ check.claimed }}
            <span class="text-xs text-muted">({{ REFERENCE_ORIGIN_LABELS[check.claimed_from] }})</span>
          </dd>
          <dt class="text-muted">
            Records show
          </dt>
          <dd :class="check.verified ? 'text-highlighted' : 'text-muted'">
            {{ check.verified ?? 'Nothing verified to compare with' }}
          </dd>
        </dl>
        <p class="mt-1 text-xs text-muted">
          {{ check.reason }}
        </p>
      </li>
    </ul>
  </WorkspaceSection>
</template>
