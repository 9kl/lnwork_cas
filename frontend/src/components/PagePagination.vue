<script setup lang="ts">
import { computed } from 'vue';

const props = withDefaults(
  defineProps<{
    page: number;
    pageSize: number;
    total: number;
    disabled?: boolean;
  }>(),
  { disabled: false },
);

const emit = defineEmits<{
  'update:page': [page: number];
  'update:pageSize': [size: number];
  change: [];
}>();

const pages = computed(() => Math.ceil(Math.max(0, props.total) / props.pageSize));

function handlePageChange(next: number) {
  emit('update:page', next);
  emit('change');
}

function handleSizeChange(size: number) {
  emit('update:pageSize', size);
  emit('update:page', 1);
  emit('change');
}
</script>

<template>
  <nav class="cas-pagination" aria-label="列表分页">
    <span>共 {{ total }} 条 · {{ pages ? `第 ${page} / ${pages} 页` : '0 页' }}</span>
    <el-pagination
      :current-page="page"
      :page-size="pageSize"
      :total="total"
      :page-sizes="[20, 50, 100]"
      layout="sizes, prev, pager, next, jumper"
      :disabled="disabled"
      background
      size="small"
      @update:current-page="handlePageChange"
      @update:page-size="handleSizeChange"
    />
  </nav>
</template>
