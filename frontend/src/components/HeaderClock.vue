<script setup lang="ts">
import { onBeforeUnmount, ref } from 'vue';
import { Clock } from '@element-plus/icons-vue';

function formatNow() {
  return new Date().toLocaleString('zh-CN', {
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
    hour12: false,
  });
}

const clock = ref(formatNow());
const timer = window.setInterval(() => {
  clock.value = formatNow();
}, 1000);

onBeforeUnmount(() => window.clearInterval(timer));
</script>

<template>
  <div class="header-clock" :title="clock">
    <el-icon><Clock /></el-icon>
    <span>{{ clock }}</span>
  </div>
</template>
