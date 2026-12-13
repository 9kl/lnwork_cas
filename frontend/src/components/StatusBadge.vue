<script setup lang="ts">
import { computed } from 'vue';

const props = defineProps<{ value?: string; label?: string }>();

const labels: Record<string, string> = {
  active: '正常',
  enabled: '启用',
  disabled: '已停用',
  locked: '已锁定',
  expired: '已过期',
  revoked: '已注销',
  expiring: '即将过期',
  temp_password: '动态临时密码',
  must_change: '待改密',
  success: '成功',
  failure: '失败',
  healthy: '正常',
  running: '运行中',
  waiting: '等待中',
  failed: '异常',
  overdue: '执行延迟',
  stopped: '已停止',
};

const tagType = computed(() => {
  const v = props.value || '';
  if (['active', 'enabled', 'success', 'healthy', 'running'].includes(v)) return 'success';
  if (['locked', 'expired', 'failure', 'failed'].includes(v)) return 'danger';
  if (['expiring', 'temp_password', 'must_change', 'waiting', 'overdue'].includes(v)) return 'warning';
  return 'info';
});
</script>

<template>
  <el-tag :type="tagType" effect="dark" size="small">
    {{ label || labels[value || ''] || value }}
  </el-tag>
</template>
