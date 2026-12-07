<script setup lang="ts">
defineProps<{ message: string }>()
</script>

<template>
  <div class="text-sm text-slate-600">
    <p>{{ message }}</p>
    <div
      v-if="$slots.default"
      class="mt-3"
    >
      <slot />
    </div>
  </div>
</template>
