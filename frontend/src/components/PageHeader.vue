<script setup lang="ts">
import { inject, onBeforeUnmount, watchEffect } from 'vue';
import { pageHeadingKey } from './pageHeading';

const props = defineProps<{ title: string; description?: string }>();
const heading = inject(pageHeadingKey, null);

watchEffect(() => {
  if (heading) {
    heading.value = { title: props.title, description: props.description };
  }
});

onBeforeUnmount(() => {
  if (heading) {
    heading.value = null;
  }
});
</script>

<template>
  <div v-if="$slots.default" class="actions" style="justify-content: flex-end; margin-bottom: 16px">
    <slot />
  </div>
</template>
