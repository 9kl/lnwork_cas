<script setup lang="ts">
const props = withDefaults(
  defineProps<{
    modelValue: boolean;
    title: string;
    size?: string | number;
    intent?: 'form' | 'info';
    busy?: boolean;
    direction?: 'rtl' | 'ltr';
  }>(),
  { size: '520px', intent: 'info', busy: false, direction: 'rtl' },
);

const emit = defineEmits<{ 'update:modelValue': [value: boolean] }>();

function handleBeforeClose(done: () => void) {
  if (props.busy) return;
  done();
}
</script>

<template>
  <el-drawer
    class="cas-drawer"
    :model-value="modelValue"
    :title="title"
    :size="size"
    :direction="direction"
    :close-on-click-modal="intent === 'info' && !busy"
    :close-on-press-escape="intent === 'info' && !busy"
    :show-close="!busy"
    :before-close="handleBeforeClose"
    destroy-on-close
    @update:model-value="emit('update:modelValue', $event)"
  >
    <slot />
    <template v-if="$slots.footer" #footer>
      <slot name="footer" />
    </template>
  </el-drawer>
</template>
