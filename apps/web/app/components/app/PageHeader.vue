<script setup lang="ts">
/**
 * The top of every page, read like a sign: status first (the `status` slot, e.g. a ticket's
 * priority), then what this is (title and description), then its details (`meta`), with what
 * you can do here on the right (`actions`). A hairline closes the block, so it reads as the
 * page's title and not as one more section. Where you are is in the sticky toolbar
 * (usePageTrail). One component, so every page lines up.
 */
const props = defineProps<{
  title: string
  description?: string
  /** Muted title, for placeholders such as "No subject". */
  muted?: boolean
}>()
</script>

<template>
  <header class="border-b border-default pb-5">
    <div class="flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
      <div class="min-w-0">
        <div
          v-if="$slots.status"
          class="mb-2.5 flex flex-wrap items-center gap-x-2.5 gap-y-1"
        >
          <slot name="status" />
        </div>
        <h1
          class="text-2xl leading-tight font-semibold tracking-tight text-pretty sm:text-[1.75rem]"
          :class="props.muted ? 'text-muted' : 'text-highlighted'"
        >
          {{ props.title }}
        </h1>
        <p
          v-if="props.description"
          class="mt-1.5 max-w-prose text-sm text-muted"
        >
          {{ props.description }}
        </p>
        <div
          v-if="$slots.meta"
          class="mt-3 flex flex-wrap items-center gap-x-5 gap-y-1.5 text-sm text-toned"
        >
          <slot name="meta" />
        </div>
      </div>
      <div
        v-if="$slots.actions"
        class="flex shrink-0 gap-2"
      >
        <slot name="actions" />
      </div>
    </div>
  </header>
</template>
