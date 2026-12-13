<script setup lang="ts">
defineProps<{ title?: string; subtitle?: string }>();
</script>

<template>
  <div class="product-brand">
    <div class="brand-icon" aria-hidden="true">ID</div>
    <div class="brand-copy">
      <strong>{{ title || 'LNWORK CAS' }}</strong>
      <small>{{ subtitle || '统一身份认证中心' }}</small>
    </div>
  </div>
</template>
