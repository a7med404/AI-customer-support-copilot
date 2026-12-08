<script setup lang="ts">
/**
 * The top of every page: what this is (title, optional sign and details) and what you can do
 * here (actions). Where you are is in the sticky toolbar (usePageTrail). One component, so
 * every page lines up.
 */
const props = defineProps<{
  title: string
  description?: string
  /** Muted title, for placeholders such as "No subject". */
  muted?: boolean
}>()

</script>

<template>
  <header class="pb-2">
    <div class="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
      <div class="flex min-w-0 items-start gap-4">
        <slot name="leading" />
        <div class="min-w-0">
          <h1
            class="text-2xl font-semibold tracking-tight text-pretty"
            :class="props.muted ? 'text-muted' : 'text-highlighted'"
          >
            {{ props.title }}
          </h1>
          <p
            v-if="props.description"
            class="mt-1 max-w-prose text-sm text-muted"
          >
            {{ props.description }}
          </p>
          <div
            v-if="$slots.meta"
            class="mt-2 flex flex-wrap items-center gap-x-5 gap-y-1 text-sm text-muted"
          >
            <slot name="meta" />
          </div>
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
