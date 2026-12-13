<script setup lang="ts">
import { ref } from 'vue';
import { ElMessage } from 'element-plus';
import AppDialog from './AppDialog.vue';
import { copyToClipboard, formatDateTime } from '../utils/format';

const props = defineProps<{
  modelValue: boolean;
  title: string;
  label: string;
  secret: string;
  username?: string;
  expiresAt?: string | null;
  note?: string;
}>();

const emit = defineEmits<{ 'update:modelValue': [value: boolean] }>();
const copied = ref(false);

async function copySecret() {
  const ok = await copyToClipboard(props.secret);
  if (ok) {
    copied.value = true;
    ElMessage.success('已复制到剪贴板');
  } else {
    ElMessage.warning('复制失败，请手动选中复制');
  }
}

function close() {
  copied.value = false;
  emit('update:modelValue', false);
}
</script>

<template>
  <AppDialog
    :model-value="modelValue"
    :title="title"
    size="small"
    intent="secret"
    @update:model-value="emit('update:modelValue', $event)"
  >
    <el-alert
      type="warning"
      :closable="false"
      show-icon
      :title="note || '此凭证仅展示一次，关闭弹窗后无法再次查看明文，请立即复制并通过安全渠道通知对应人员。'"
      style="margin-bottom: 18px"
    />
    <div v-if="username" style="margin-bottom: 12px; color: var(--cas-muted)">
      关联账号：<strong style="color: var(--cas-text)">{{ username }}</strong>
    </div>
    <div style="margin-bottom: 8px; font-size: 13px; color: var(--cas-muted)">{{ label }}</div>
    <div class="secret-box">
      <span>{{ secret }}</span>
      <el-button type="primary" size="small" @click="copySecret">
        {{ copied ? '已复制' : '复制' }}
      </el-button>
    </div>
    <div v-if="expiresAt" style="margin-top: 14px; font-size: 13px; color: var(--cas-muted)">
      有效期截止：<strong style="color: var(--cas-warning)">{{ formatDateTime(expiresAt) }}</strong>
      （逾期自动失效，首次登录须强制修改密码）
    </div>
    <template #footer>
      <el-button type="primary" @click="close">我已妥善保存，关闭</el-button>
    </template>
  </AppDialog>
</template>
