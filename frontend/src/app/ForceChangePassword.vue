<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue';
import { useRouter } from 'vue-router';
import { ElMessage } from 'element-plus';
import { apiRequest, ApiError } from '../api/client';
import { useAuthStore } from '../stores/auth';
import { encryptField } from '../utils/sm2';
import AsyncError from '../components/AsyncError.vue';
import ProductBrand from '../components/ProductBrand.vue';

const router = useRouter();
const auth = useAuthStore();

const busy = ref(false);
const error = ref('');
const form = reactive({
  currentPassword: '',
  newPassword: '',
  confirmPassword: '',
});

const pending = computed(() => auth.pendingPasswordChange);

const reasonMeta = computed(() => {
  const r = pending.value?.reason;
  if (r === 'temp_password') {
    return {
      title: '动态临时密码首次登录',
      desc: '您正在使用管理员下发的动态临时密码，请立即设置个人专属强密码以完成激活。',
    };
  }
  if (r === 'password_expired') {
    return {
      title: '密码已过安全有效期',
      desc: '根据账号安全策略，您的密码已到期，请立即修改新密码后继续使用各业务系统。',
    };
  }
  return {
    title: '首次登录强制修改密码',
    desc: '为保障账号安全，首次登录须立即更新初始密码，设置完成后将重新登录认证。',
  };
});

const checks = computed(() => {
  const pwd = form.newPassword;
  const minLen = auth.publicConfig?.password_policy.min_length || 8;
  return [
    { label: `长度不少于 ${minLen} 位且不含空格`, ok: pwd.length >= minLen && !/\s/.test(pwd) },
    { label: '包含大写字母 (A-Z)', ok: /[A-Z]/.test(pwd) },
    { label: '包含小写字母 (a-z)', ok: /[a-z]/.test(pwd) },
    { label: '包含数字 (0-9)', ok: /\d/.test(pwd) },
    { label: '包含特殊字符 (如 @#$%!?)', ok: /[^A-Za-z0-9]/.test(pwd) },
    { label: '两次输入的新密码一致', ok: Boolean(pwd) && pwd === form.confirmPassword },
  ];
});

async function submit() {
  if (!pending.value) {
    router.replace('/login');
    return;
  }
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
      token: pending.value.token,
      suppressUnauthorizedEvent: true,
      body: {
        current_password: cur.value,
        new_password: next.value,
        encrypted: cur.encrypted,
      },
    });
    const service = pending.value.service;
    auth.setPendingPasswordChange(null);
    ElMessage.success('密码修改成功，请使用新密码登录');
    const query: Record<string, string> = { password_changed: '1' };
    if (service) query.service = service;
    await router.replace({ path: '/login', query });
  } catch (err) {
    error.value = err instanceof ApiError ? err.message : '修改密码失败，请重试';
  } finally {
    busy.value = false;
  }
}

onMounted(async () => {
  await auth.loadPublicConfig();
  if (!pending.value) {
    router.replace('/login');
  }
});
</script>

<template>
  <div class="force-page">
    <div class="force-card">
      <div style="margin-bottom: 20px">
        <ProductBrand title="领数云统一身份认证" subtitle="账号安全升级" />
      </div>

      <el-alert
        type="warning"
        :title="reasonMeta.title"
        :description="reasonMeta.desc"
        :closable="false"
        show-icon
        style="margin-bottom: 20px"
      />

      <div v-if="pending" style="margin-bottom: 16px; font-size: 13px; color: var(--cas-muted)">
        当前账号：<strong style="color: var(--cas-text)">{{ pending.displayName }} ({{ pending.username }})</strong>
      </div>

      <AsyncError v-if="error" :message="error" style="margin-bottom: 16px" />

      <el-form label-position="top" @submit.prevent="submit">
        <el-form-item label="当前密码 / 动态临时密码" required>
          <el-input
            v-model="form.currentPassword"
            type="password"
            size="large"
            show-password
            placeholder="请输入刚才登录使用的密码"
          />
        </el-form-item>
        <el-form-item label="设置新密码" required>
          <el-input
            v-model="form.newPassword"
            type="password"
            size="large"
            show-password
            placeholder="请输入符合复杂度要求的新密码"
          />
        </el-form-item>
        <el-form-item label="确认新密码" required>
          <el-input
            v-model="form.confirmPassword"
            type="password"
            size="large"
            show-password
            placeholder="请再次输入新密码"
          />
        </el-form-item>

        <ul class="pwd-checklist">
          <li v-for="item in checks" :key="item.label" :class="{ ok: item.ok }">
            <span>{{ item.ok ? '✓' : '○' }}</span>
            <span>{{ item.label }}</span>
          </li>
        </ul>

        <div class="actions" style="justify-content: space-between; margin-top: 20px">
          <el-button @click="router.replace('/login')">返回登录</el-button>
          <el-button type="primary" native-type="submit" :loading="busy">确认修改密码</el-button>
        </div>
      </el-form>
    </div>
  </div>
</template>

<style scoped>
.force-page {
  min-height: 100dvh;
  display: grid;
  place-items: center;
  padding: 24px;
  background: var(--cas-bg);
}

.force-card {
  width: 480px;
  max-width: 100%;
  background: var(--cas-surface);
  border: 1px solid var(--cas-border);
  border-radius: 12px;
  padding: 32px;
}

.pwd-checklist {
  list-style: none;
  margin: 8px 0 0;
  padding: 12px 14px;
  background: var(--cas-surface-alt);
  border-radius: 8px;
  display: grid;
  gap: 6px;
  font-size: 12px;
  color: var(--cas-muted);
}

.pwd-checklist li {
  display: flex;
  gap: 8px;
}

.pwd-checklist li.ok {
  color: var(--cas-success);
}
</style>
