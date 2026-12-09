<script setup lang="ts">
import type { InformationSource } from '~~/types/aliases'
import type { BackendHealth } from '~/composables/useBackendHealth'

/**
 * A first-visit guide to the demo, above the inbox: what SupportPilot is, how to try it, and a
 * key to the sign plates the ticket view uses. Shown only when analysis replays recordings
 * (the public demo). Health is read on the server too, so the band is in the first render and
 * doesn't push the inbox down after the page loads.
 */
const { data: health } = await useFetch<BackendHealth>('/api/v1/health', {
  key: 'demo-intro-health',
  pick: ['llm_provider'],
})

const MEANINGS: Record<InformationSource, string> = {
  ticket: 'What the customer wrote',
  llm: 'The AI\'s reading, not checked',
  business_api: 'From booking and payment records',
  policy_retrieval: 'ParkFly\'s policy wording',
  rules: 'Checked by fixed rules',
}
const sources = Object.keys(MEANINGS) as InformationSource[]
const steps = ['Open a ticket', 'Press Analyse ticket', 'Read the signs: each section says where its information comes from']
</script>

<template>
  <section
    v-if="health?.llm_provider === 'replay'"
    aria-labelledby="demo-intro-title"
    class="rounded bg-default px-5 py-5 ring-1 ring-default sm:px-6"
  >
    <h2
      id="demo-intro-title"
      class="text-base font-semibold text-highlighted"
    >
      How this demo works
    </h2>
    <p class="mt-1 max-w-prose text-sm text-muted">
      SupportPilot reads support tickets for ParkFly, a made-up airport parking company, and shows a support agent what's verified and what isn't.
    </p>

    <ol class="mt-4 grid gap-x-6 gap-y-2 text-sm sm:grid-cols-3">
      <li
        v-for="(step, index) in steps"
        :key="step"
        class="flex gap-2.5"
      >
        <span
          class="flex size-6 shrink-0 items-center justify-center rounded-full bg-inverted text-xs font-bold text-inverted tabular-nums"
          aria-hidden="true"
        >{{ index + 1 }}</span>
        <span class="pt-0.5 text-highlighted">{{ step }}</span>
      </li>
    </ol>

    <!-- The key reuses the real plate styles and labels, so it can't drift from the ticket view. -->
    <ul
      class="mt-5 grid grid-cols-2 gap-2 lg:grid-cols-5"
      aria-label="Sign key"
    >
      <li
        v-for="source in sources"
        :key="source"
        class="overflow-hidden rounded ring-1 ring-default"
      >
        <span
          class="block px-3 py-1.5 text-xs font-semibold"
          :class="SOURCE_PLATE_CLASSES[source]"
        >{{ SOURCE_LABELS[source] }}</span>
        <span class="block px-3 py-2 text-xs text-muted">{{ MEANINGS[source] }}</span>
      </li>
    </ul>

    <p class="mt-4 flex gap-2 text-xs text-muted">
      <UIcon
        name="i-lucide-history"
        class="mt-px size-3.5 shrink-0"
        aria-hidden="true"
      />
      Analysis replays recorded AI answers, so no live AI runs in this demo.
    </p>
  </section>
</template>
