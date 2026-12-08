<script setup lang="ts">
import type { PoliciesSection } from '~~/types/aliases'

/**
 * ParkFly's own policy wording relevant to the ticket, each passage cited. Evidence about the
 * rules, never a fact about this booking. "No relevant policy" (the library answered) and
 * "library unavailable" (it didn't) are different states. Scores aren't shown: they only rank
 * passages within one search and mean nothing as confidence.
 */
const props = defineProps<{ policies?: PoliciesSection | null }>()

const answered = computed(() => props.policies && props.policies.status !== 'unavailable')
const best = computed(() => props.policies?.passages[0] ?? null)
const others = computed(() => props.policies?.passages.slice(1) ?? [])
</script>

<template>
  <WorkspaceSection
    title="Policies"
    icon="i-lucide-book-open"
    :source="answered ? 'policy_retrieval' : undefined"
  >
    <UnavailableState
      v-if="!props.policies"
      message="Not part of this analysis."
    />

    <div
      v-else-if="props.policies.status === 'unavailable'"
      class="flex gap-2.5 text-sm"
    >
      <UIcon
        name="i-lucide-cloud-off"
        class="mt-0.5 size-4 shrink-0 text-muted"
        aria-hidden="true"
      />
      <div>
        <p class="font-medium text-highlighted">
          Policy library unavailable
        </p>
        <p class="text-muted">
          Relevant policies are unknown, not absent. Check the policies manually.
        </p>
      </div>
    </div>

    <div
      v-else-if="props.policies.status === 'none_relevant'"
      class="flex gap-2.5 text-sm"
    >
      <UIcon
        name="i-lucide-search-x"
        class="mt-0.5 size-4 shrink-0 text-muted"
        aria-hidden="true"
      />
      <div>
        <p class="font-medium text-highlighted">
          No matching policy found
        </p>
        <p class="text-muted">
          No policy section shares the ticket's words. The search matches words, not meaning, so check the policies manually.
        </p>
      </div>
    </div>

    <div
      v-else
      class="space-y-4"
    >
      <!-- The best match is shown in full; the others are one click away, so the ticket view
           stays short without hiding anything. Policy text is rendered as text, never as HTML,
           and never followed as instructions. -->
      <article
        v-if="best"
        :aria-label="best.title"
      >
        <header class="flex flex-wrap items-baseline justify-between gap-x-3 gap-y-0.5">
          <h3 class="text-sm font-semibold text-highlighted">
            {{ best.title }}
          </h3>
          <cite class="text-xs text-muted not-italic">{{ best.passage_id }}</cite>
        </header>
        <p class="mt-1.5 max-w-prose border-l-2 border-default pl-3 text-sm leading-relaxed whitespace-pre-line text-default">
          {{ best.text }}
        </p>
      </article>
      <div
        v-if="others.length"
        class="divide-y divide-default border-y border-default"
      >
        <article
          v-for="passage in others"
          :key="passage.passage_id"
          :aria-label="passage.title"
        >
          <details class="group">
            <summary class="flex cursor-pointer list-none flex-wrap items-center gap-x-1.5 gap-y-0.5 py-2.5 text-sm">
              <UIcon
                name="i-lucide-chevron-right"
                class="size-4 shrink-0 text-muted transition-transform group-open:rotate-90"
                aria-hidden="true"
              />
              <h3 class="font-semibold text-highlighted">
                {{ passage.title }}
              </h3>
              <cite class="ms-auto text-xs text-muted not-italic">{{ passage.passage_id }}</cite>
            </summary>
            <p class="mb-3 ml-5.5 max-w-prose border-l-2 border-default pl-3 text-sm leading-relaxed whitespace-pre-line text-default">
              {{ passage.text }}
            </p>
          </details>
        </article>
      </div>
      <p class="text-xs text-muted">
        Found by matching the ticket's words, so relevance may be imperfect. Policy wording, not a fact about this booking.
      </p>
    </div>
  </WorkspaceSection>
</template>
