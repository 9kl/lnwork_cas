<script setup lang="ts">
import { computed, onMounted, ref } from 'vue';
import { useRouter } from 'vue-router';
import { ElMessage } from 'element-plus';
import { apiRequest, ApiError } from '../api/client';
import type { AuthUser, PortalSubsystem, PublicConfig, ThemePublicConfig } from '../api/types';
import { useAuthStore } from '../stores/auth';
import { confirmAction } from '../components/confirm';
import { resolveThemeModule } from '../themes/registry';
import AppDialog from '../components/AppDialog.vue';
import PasswordDrawer from '../components/PasswordDrawer.vue';

interface PortalOverviewResponse {
  user: AuthUser;
  branding: PublicConfig['branding'];
  theme?: ThemePublicConfig;
  subsystems: PortalSubsystem[];
}

const router = useRouter();
const auth = useAuthStore();

const loading = ref(false);
const error = ref('');
const portal = ref<PortalOverviewResponse | null>(null);
const themeResolved = ref(Boolean(auth.publicConfig?.theme?.active_theme));
const passwordOpen = ref(false);
const defaultDialogOpen = ref(false);
const selectedDefaultSub = ref<string>('');
const savingDefault = ref(false);
const launchingId = ref('');

const defaultBranding: PublicConfig['branding'] = {
  site_title: '领数云统一身份认证',
  portal_title: '领数云开放平台',
  copyright: '成都领数云科技有限公司',
  support_text: '',
  login_tips: '',
  logo_url: '',
  login_bg_url: '',
};

const defaultTheme: ThemePublicConfig = {
  active_theme: 'dark-tech',
  login_bg_url: '',
  login_bg_type: '',
  portal_bg_url: '',
  portal_bg_type: '',
};

const branding = computed(
  () => portal.value?.branding || auth.publicConfig?.branding || defaultBranding,
);
const themeConfig = computed(
  () => portal.value?.theme || auth.publicConfig?.theme || defaultTheme,
);
const themeModule = computed(() => resolveThemeModule(themeConfig.value.active_theme));

const currentUser = computed<AuthUser>(
  () =>
    portal.value?.user ||
    auth.user || {
      id: '',
      username: '',
      display_name: '',
      phone: '',
      email: '',
      department: '',
      job_title: '',
      is_super_admin: false,
      status: 'active',
      last_login_at: null,
      last_login_ip: '',
      security: {
        must_change_password: false,
        must_change_reason: '',
        is_temp_password: false,
        temp_password_expired: false,
        temp_password_expires_at: null,
        password_changed_at: null,
        password_expires_at: null,
        password_expired: false,
        password_expiring_soon: false,
        days_until_expiry: null,
        locked: false,
        locked_until: null,
      },
    },
);

const expiringWarning = computed(() => {
  const sec = currentUser.value.security;
  if (!sec || !sec.password_expiring_soon) return '';
  return `您的密码将在 ${sec.days_until_expiry} 天后过期，建议尽快修改新密码，避免到期后影响业务系统登录。`;
});

async function loadPortal() {
  loading.value = true;
  error.value = '';
  try {
    const data = await apiRequest<PortalOverviewResponse>('/api/portal/overview');
    portal.value = data;
    auth.setUser(data.user);
    if (auth.publicConfig && data.theme) {
      auth.persistPublicConfig({
        ...auth.publicConfig,
        branding: data.branding,
        theme: data.theme,
      });
    }
    selectedDefaultSub.value = data.user.default_subsystem_id || '';
  } catch (err) {
    error.value = err instanceof ApiError ? err.message : '加载门户数据失败';
  } finally {
    loading.value = false;
    themeResolved.value = true;
  }
}

async function launch(subsystemId: string, shortcutId?: string) {
  launchingId.value = shortcutId || subsystemId;
  try {
    const res = await apiRequest<{ redirect_url: string }>('/api/portal/launch', {
      method: 'POST',
      body: { subsystem_id: subsystemId, shortcut_id: shortcutId || '' },
    });
    window.open(res.redirect_url, '_blank', 'noopener');
  } catch (err) {
    ElMessage.error(err instanceof ApiError ? err.message : '签发单点登录票据失败');
  } finally {
    launchingId.value = '';
  }
}

async function saveDefaultSubsystem() {
  savingDefault.value = true;
  try {
    await apiRequest('/api/auth/default-subsystem', {
      method: 'PUT',
      body: { subsystem_id: selectedDefaultSub.value || null },
    });
    ElMessage.success('默认进入系统已更新');
    defaultDialogOpen.value = false;
    await loadPortal();
  } catch (err) {
    ElMessage.error(err instanceof ApiError ? err.message : '保存失败');
  } finally {
    savingDefault.value = false;
  }
}

function handleOpenAdmin() {
  if (!currentUser.value.is_super_admin) {
    ElMessage.warning('无权访问管理控制台，仅限超级管理员操作');
    return;
  }
  router.push('/admin/overview');
}

function handleOpenProfile() {
  router.push('/profile');
}

async function handleLogout() {
  try {
    await confirmAction(
      '确认退出统一身份认证？所有支持单点登出的业务系统将同步退出。',
      '登出确认',
      { confirmButtonText: '退出登录', type: 'warning' },
    );
    await auth.logout();
    router.replace('/login');
  } catch {
    // cancelled
  }
}

async function handlePasswordChanged() {
  ElMessage.success('密码修改成功，请重新登录');
  await auth.logout();
  router.replace('/login');
}

onMounted(loadPortal);
</script>

<template>
  <component
    v-if="themeResolved"
    :is="themeModule.PortalView"
    :user="currentUser"
    :branding="branding"
    :theme="themeConfig"
    :subsystems="portal?.subsystems || []"
    :loading="loading"
    :error="error"
    :expiring-warning="expiringWarning"
    :launching-id="launchingId"
    @launch="launch"
    @open-admin="handleOpenAdmin"
    @open-profile="handleOpenProfile"
    @open-default-system="defaultDialogOpen = true"
    @open-password="passwordOpen = true"
    @logout="handleLogout"
  />
  <div v-else class="cas-theme-boot" />

  <AppDialog v-model="defaultDialogOpen" title="设置默认进入系统" size="small" :busy="savingDefault">
    <p class="muted" style="margin-top: 0">
      设置默认系统后，下次直接访问认证中心登录成功将自动单点跳转到该业务系统；留空则停留在统一门户。
    </p>
    <el-select v-model="selectedDefaultSub" clearable placeholder="停留在统一门户首页">
      <el-option
        v-for="sub in portal?.subsystems || []"
        :key="sub.id"
        :label="sub.name"
        :value="sub.id"
      />
    </el-select>
    <template #footer="{ close }">
      <el-button :disabled="savingDefault" @click="close">取消</el-button>
      <el-button type="primary" :loading="savingDefault" @click="saveDefaultSubsystem">
        保存设置
      </el-button>
    </template>
  </AppDialog>

  <PasswordDrawer
    v-model="passwordOpen"
    :username="currentUser.username"
    @changed="handlePasswordChanged"
  />
</template>

<style scoped>
.cas-theme-boot {
  min-height: 100dvh;
  background: #061830;
}
</style>
