<script setup lang="ts">
const props = withDefaults(
  defineProps<{
    modelValue: boolean;
    title: string;
    size?: 'small' | 'medium' | 'large';
    intent?: 'form' | 'info' | 'secret';
    busy?: boolean;
  }>(),
  { size: 'medium', intent: 'form', busy: false },
);

const emit = defineEmits<{ 'update:modelValue': [value: boolean] }>();

function handleBeforeClose(done: () => void) {
  if (props.busy) return;
  done();
}

function close() {
  if (props.busy) return;
  emit('update:modelValue', false);
}
</script>

<template>
  <el-dialog
    class="cas-dialog"
    :model-value="modelValue"
    :title="title"
    :width="{ small: '520px', medium: '720px', large: '920px' }[size]"
    :close-on-click-modal="intent === 'info' && !busy"
    :close-on-press-escape="intent === 'info' && !busy"
    :show-close="!busy && intent !== 'secret'"
    :before-close="handleBeforeClose"
    destroy-on-close
    align-center
    @update:model-value="emit('update:modelValue', $event)"
  >
    <slot />
    <template #footer>
      <slot name="footer" :close="close">
        <el-button :disabled="busy" @click="close">关闭</el-button>
      </slot>
    </template>
  </el-dialog>
</template>
