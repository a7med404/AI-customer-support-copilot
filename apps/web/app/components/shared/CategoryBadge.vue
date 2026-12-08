<script setup lang="ts">
import type { Category, Subcategory } from '~~/types/aliases'

/** What a ticket is about: the category family's colour and icon, with the labels in text. */
const props = defineProps<{ category: Category, subcategory?: Subcategory | null }>()

const style = computed(() => CATEGORY_STYLES[props.category])
</script>

<template>
  <UBadge
    :color="style.color"
    variant="subtle"
    :icon="style.icon"
    class="max-w-full"
  >
    <span class="truncate">
      {{ CATEGORY_LABELS[props.category] }}<template v-if="props.subcategory">
        <span
          class="opacity-60"
          aria-hidden="true"
        > › </span><span class="sr-only">, </span>{{ SUBCATEGORY_LABELS[props.subcategory] }}
      </template>
    </span>
  </UBadge>
</template>
