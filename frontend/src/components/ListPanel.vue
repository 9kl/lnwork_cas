<script setup lang="ts">
import AsyncError from './AsyncError.vue';

defineProps<{ title?: string; error?: string }>();
defineEmits<{ search: [] }>();
</script>

<template>
  <section class="list-panel">
    <header v-if="title || $slots.heading || $slots.actions" class="list-panel__header">
      <div class="list-panel__heading">
        <h2 v-if="title">{{ title }}</h2>
        <slot name="heading" />
      </div>
      <div v-if="$slots.actions" class="list-panel__actions">
        <slot name="actions" />
      </div>
    </header>
    <form v-if="$slots.filters" class="list-panel__filters" @submit.prevent="$emit('search')">
      <slot name="filters" />
    </form>
    <div v-if="error || $slots.feedback" class="list-panel__feedback">
      <AsyncError v-if="error" :message="error" />
      <slot name="feedback" />
    </div>
    <div class="list-panel__body">
      <slot />
    </div>
    <slot name="pagination" />
  </section>
</template>
