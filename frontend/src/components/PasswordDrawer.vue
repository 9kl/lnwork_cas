<script setup lang="ts">
import { reactive, ref, watch } from 'vue';
import AppDrawer from './AppDrawer.vue';
import AsyncError from './AsyncError.vue';
import { apiRequest, ApiError } from '../api/client';
import { useAuthStore } from '../stores/auth';
import { encryptField } from '../utils/sm2';

const props = defineProps<{ modelValue: boolean; username: string }>();
const emit = defineEmits<{ 'update:modelValue': [value: boolean]; changed: [] }>();

const auth = useAuthStore();
const busy = ref(false);
const error = ref('');
const form = reactive({
  currentPassword: '',
  newPassword: '',
  confirmPassword: '',
});

watch(
  () => props.modelValue,
  (open) => {
    if (!open) {
      form.currentPassword = '';
      form.newPassword = '';
      form.confirmPassword = '';
      error.value = '';
    }
  },
);

async function submit() {
  error.value = '';
  if (!form.currentPassword || !form.newPassword) {
    error.value = '请完整填写当前密码与新密码';
    return;
  }
  if (form.newPassword !== form.confirmPassword) {
    error.value = '两次输入的新密码不一致';
    return;
  }
  busy.value = true;
  try {
    const cfg = await auth.loadPublicConfig();
    const cur = encryptField(form.currentPassword, cfg.sm2);
    const next = encryptField(form.newPassword, cfg.sm2);
    await apiRequest('/api/auth/change-password', {
      method: 'POST',
      body: {
        current_password: cur.value,
        new_password: next.value,
        encrypted: cur.encrypted,
      },
      suppressUnauthorizedEvent: true,
    });
    emit('update:modelValue', false);
    emit('changed');
  } catch (err) {
    error.value = err instanceof ApiError ? err.message : '修改密码失败，请重试';
  } finally {
    busy.value = false;
  }
}
</script>

<template>
  <AppDrawer
    :model-value="modelValue"
    :title="`修改密码 · ${username}`"
    intent="form"
    :busy="busy"
    @update:model-value="emit('update:modelValue', $event)"
  >
    <AsyncError v-if="error" :message="error" style="margin-bottom: 16px" />
    <el-alert
      type="info"
      :closable="false"
      show-icon
      title="密码安全要求：至少 8 位，须同时包含大写字母、小写字母、数字和特殊字符，且不可复用近期历史密码。修改成功后当前会话将退出。"
      style="margin-bottom: 20px"
    />
    <el-form label-position="top" @submit.prevent="submit">
      <el-form-item label="当前密码" required>
        <el-input
          v-model="form.currentPassword"
          type="password"
          show-password
          autocomplete="current-password"
          placeholder="请输入当前密码"
        />
      </el-form-item>
      <el-form-item label="新密码" required>
        <el-input
          v-model="form.newPassword"
          type="password"
          show-password
          autocomplete="new-password"
          placeholder="请输入高强度新密码"
        />
      </el-form-item>
      <el-form-item label="确认新密码" required>
        <el-input
          v-model="form.confirmPassword"
          type="password"
          show-password
          autocomplete="new-password"
          placeholder="请再次输入新密码"
        />
      </el-form-item>
    </el-form>
    <template #footer>
      <el-button :disabled="busy" @click="emit('update:modelValue', false)">取消</el-button>
      <el-button type="primary" :loading="busy" @click="submit">保存密码</el-button>
    </template>
  </AppDrawer>
</template>
