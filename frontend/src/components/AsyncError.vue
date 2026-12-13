<script setup lang="ts">
defineProps<{ message?: string }>();
</script>

<template>
  <el-alert v-if="message" type="error" :title="message" :closable="false" show-icon />
</template>
