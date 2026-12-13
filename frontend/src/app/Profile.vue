<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue';
import { useRouter } from 'vue-router';
import { ElMessage } from 'element-plus';
import { ArrowLeft, Key, Setting, SwitchButton, User as UserIcon } from '@element-plus/icons-vue';
import { apiRequest, ApiError } from '../api/client';
import type { AuthUser } from '../api/types';
import { useAuthStore } from '../stores/auth';
import { confirmAction } from '../components/confirm';
import PasswordDrawer from '../components/PasswordDrawer.vue';
import suiningLogo from '../themes/zitonggou/assets/suining-logo.jpg';
import darkTechBg from '../themes/dark-tech/assets/portal-bg.jpg';
import lightEnterpriseBg from '../themes/light-enterprise/assets/portal-bg.jpg';

const router = useRouter();
const auth = useAuthStore();

const loading = ref(false);
const saving = ref(false);
const passwordOpen = ref(false);

const form = reactive({
  display_name: '',
  phone: '',
  email: '',
  department: '',
  job_title: '',
});

const user = computed(() => auth.user);
const activeTheme = computed(() => auth.publicConfig?.theme?.active_theme || 'dark-tech');
const isLight = computed(() => activeTheme.value === 'light-enterprise');
const isZitonggou = computed(() => activeTheme.value === 'zitonggou');
const portalTitle = computed(
  () => auth.publicConfig?.branding?.portal_title || '统一身份认证门户',
);

const bgStyle = computed(() => {
  if (isZitonggou.value) {
    return {
      backgroundImage: `linear-gradient(155deg, rgba(6, 24, 48, 0.78), rgba(8, 38, 66, 0.84)), url(/assets/backgrounds/zitonggou-portal-bg.jpg)`,
      backgroundSize: 'cover',
      backgroundPosition: 'center',
    };
  }
  if (isLight.value) {
    return {
      backgroundImage: `url(${lightEnterpriseBg})`,
      backgroundSize: 'cover',
      backgroundPosition: 'center',
    };
  }
  return {
    backgroundImage: `linear-gradient(180deg, rgba(7, 14, 29, 0.45), rgba(7, 14, 29, 0.76)), url(${darkTechBg})`,
    backgroundSize: 'cover',
    backgroundPosition: 'center',
  };
});

const avatarText = computed(() => {
  const name = (user.value?.display_name || user.value?.username || 'U').trim();
  return name.slice(0, 1).toUpperCase();
});

function formatTime(iso: string | null | undefined): string {
  if (!iso) return '—';
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return d.toLocaleString('zh-CN', { hour12: false });
}

function syncForm(u: AuthUser | null) {
  if (!u) return;
  form.display_name = u.display_name || '';
  form.phone = u.phone || '';
  form.email = u.email || '';
  form.department = u.department || '';
  form.job_title = u.job_title || '';
}

async function loadProfile() {
  loading.value = true;
  try {
    await auth.loadPublicConfig();
    const me = await apiRequest<AuthUser>('/api/auth/me');
    auth.setUser(me);
    syncForm(me);
  } catch (err) {
    ElMessage.error(err instanceof ApiError ? err.message : '加载个人信息失败');
  } finally {
    loading.value = false;
  }
}

async function saveProfile() {
  saving.value = true;
  try {
    const updated = await apiRequest<AuthUser>('/api/auth/profile', {
      method: 'PUT',
      body: { ...form },
    });
    auth.setUser(updated);
    syncForm(updated);
    ElMessage.success('个人信息已更新');
  } catch (err) {
    ElMessage.error(err instanceof ApiError ? err.message : '保存失败');
  } finally {
    saving.value = false;
  }
}

function goAdmin() {
  if (!user.value?.is_super_admin) {
    ElMessage.warning('无权访问管理控制台，仅限超级管理员操作');
    return;
  }
  router.push('/admin/overview');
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

onMounted(loadProfile);
</script>

<template>
  <div
    class="profile-page"
    :class="{ 'is-light': isLight, 'is-ztg': isZitonggou }"
    :style="bgStyle"
  >
    <header class="profile-topbar">
      <div class="topbar-left">
        <button type="button" class="back-btn" @click="router.push('/portal')">
          <el-icon><ArrowLeft /></el-icon>
          <span>返回应用门户</span>
        </button>
        <div class="brand-chip">
          <img v-if="isZitonggou" :src="suiningLogo" alt="Logo" class="brand-logo" />
          <span>{{ portalTitle }} · 个人中心</span>
        </div>
      </div>

      <div class="topbar-right">
        <button
          v-if="user?.is_super_admin"
          type="button"
          class="top-action primary"
          @click="goAdmin"
        >
          <el-icon><Setting /></el-icon>
          <span>管理控制台</span>
        </button>
        <button type="button" class="top-action" @click="handleLogout">
          <el-icon><SwitchButton /></el-icon>
          <span>退出登录</span>
        </button>
      </div>
    </header>

    <main class="profile-main" v-loading="loading">
      <!-- Left identity card -->
      <aside class="glass-card identity-card">
        <div class="avatar-ring" :class="{ admin: user?.is_super_admin }">
          <img v-if="user?.avatar_url" :src="user.avatar_url" alt="头像" class="avatar-img" />
          <span v-else class="avatar-monogram">{{ avatarText }}</span>
          <span class="online-dot" title="当前在线" />
        </div>

        <h1 class="id-name">{{ user?.display_name || user?.username }}</h1>
        <code class="id-username">@{{ user?.username }}</code>

        <div class="id-badges">
          <span class="role-pill" :class="{ super: user?.is_super_admin }">
            {{ user?.is_super_admin ? '超级管理员' : '普通用户' }}
          </span>
          <span class="state-pill">
            {{ user?.status === 'active' ? '账号正常' : '已停用' }}
          </span>
        </div>

        <dl class="id-meta">
          <div>
            <dt>最近登录时间</dt>
            <dd>{{ formatTime(user?.last_login_at) }}</dd>
          </div>
          <div>
            <dt>最近登录 IP</dt>
            <dd>{{ user?.last_login_ip || '—' }}</dd>
          </div>
          <div>
            <dt>最近修改密码</dt>
            <dd>{{ formatTime(user?.security?.password_changed_at) }}</dd>
          </div>
          <div>
            <dt>密码有效期</dt>
            <dd>
              <template v-if="user?.security?.password_expires_at">
                {{ formatTime(user.security.password_expires_at) }}
                <span v-if="user.security.days_until_expiry !== null" class="days-hint">
                  （剩余 {{ user.security.days_until_expiry }} 天）
                </span>
              </template>
              <template v-else>永不过期</template>
            </dd>
          </div>
        </dl>

        <div class="id-actions">
          <button type="button" class="glass-btn primary" @click="passwordOpen = true">
            <el-icon><Key /></el-icon>
            <span>修改登录密码</span>
          </button>
        </div>
      </aside>

      <!-- Right editable details card -->
      <section class="glass-card detail-card">
        <div class="card-head">
          <div class="card-head-title">
            <el-icon><UserIcon /></el-icon>
            <div>
              <h2>个人基本信息</h2>
              <p>维护您的显示名称与联系方式，同步应用于统一身份认证及各业务子系统。</p>
            </div>
          </div>
        </div>

        <el-form label-position="top" class="profile-form" @submit.prevent="saveProfile">
          <div class="form-grid-2">
            <el-form-item label="登录账号（不可修改）">
              <el-input :model-value="user?.username || ''" disabled />
            </el-form-item>
            <el-form-item label="姓名 / 显示名称">
              <el-input
                v-model="form.display_name"
                maxlength="64"
                placeholder="请输入姓名或显示名称"
              />
            </el-form-item>
            <el-form-item label="手机号码">
              <el-input v-model="form.phone" maxlength="32" placeholder="请输入联系电话" />
            </el-form-item>
            <el-form-item label="电子邮箱">
              <el-input v-model="form.email" maxlength="128" placeholder="请输入工作邮箱" />
            </el-form-item>
            <el-form-item label="所属部门">
              <el-input v-model="form.department" maxlength="128" placeholder="请输入部门名称" />
            </el-form-item>
            <el-form-item label="职务">
              <el-input v-model="form.job_title" maxlength="64" placeholder="请输入岗位职务" />
            </el-form-item>
          </div>

          <div class="form-footer">
            <el-button @click="syncForm(user)">重置更改</el-button>
            <el-button type="primary" :loading="saving" @click="saveProfile">
              保存个人信息
            </el-button>
          </div>
        </el-form>
      </section>
    </main>

    <PasswordDrawer
      v-model="passwordOpen"
      :username="user?.username || ''"
      @changed="handlePasswordChanged"
    />
  </div>
</template>

<style scoped>
.profile-page {
  min-height: 100dvh;
  background: radial-gradient(circle at 18% 12%, #13284b 0%, #071226 65%, #050a14 100%);
  color: #e6f4ff;
  display: flex;
  flex-direction: column;
}

.profile-page.is-light {
  background: #f1f5f9;
  color: #0f172a;
}

.profile-topbar {
  height: 68px;
  padding: 0 28px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  background: rgba(8, 28, 54, 0.56);
  backdrop-filter: blur(18px) saturate(160%);
  border-bottom: 1px solid rgba(183, 238, 255, 0.16);
}

.is-light .profile-topbar {
  background: rgba(255, 255, 255, 0.92);
  border-bottom-color: #e2e8f0;
}

.topbar-left,
.topbar-right {
  display: flex;
  align-items: center;
  gap: 14px;
}

.back-btn,
.top-action {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 8px 14px;
  border-radius: 10px;
  border: 1px solid rgba(183, 238, 255, 0.25);
  background: rgba(54, 107, 138, 0.28);
  color: #e0f7ff;
  font-size: 13px;
  font-weight: 500;
  cursor: pointer;
  transition: background 0.2s, border-color 0.2s, transform 0.2s;
}

.back-btn:hover,
.top-action:hover {
  background: rgba(35, 163, 188, 0.44);
  border-color: rgba(183, 238, 255, 0.55);
  transform: translateY(-1px);
}

.top-action.primary {
  background: linear-gradient(135deg, #2563eb, #0ea5e9);
  border-color: rgba(186, 230, 253, 0.55);
  color: #ffffff;
}

.is-light .back-btn,
.is-light .top-action {
  background: #ffffff;
  border-color: #cbd5e1;
  color: #0f172a;
}

.is-light .top-action.primary {
  background: #2563eb;
  color: #ffffff;
}

.brand-chip {
  display: inline-flex;
  align-items: center;
  gap: 10px;
  font-size: 15px;
  font-weight: 600;
  color: #b7eeff;
}

.is-light .brand-chip {
  color: #1e293b;
}

.brand-logo {
  width: 30px;
  height: 30px;
  border-radius: 50%;
  object-fit: cover;
}

.profile-main {
  flex: 1;
  width: 100%;
  max-width: 1120px;
  margin: 0 auto;
  padding: 36px 24px 48px;
  display: grid;
  grid-template-columns: 330px minmax(0, 1fr);
  gap: 24px;
  align-items: start;
}

.glass-card {
  position: relative;
  border-radius: 22px;
  background: linear-gradient(
    145deg,
    rgba(22, 68, 108, 0.52),
    rgba(10, 34, 62, 0.62)
  );
  backdrop-filter: blur(22px) saturate(165%);
  border: 1px solid rgba(183, 238, 255, 0.24);
  box-shadow:
    0 20px 50px rgba(0, 10, 28, 0.42),
    inset 0 1px 1px rgba(255, 255, 255, 0.28);
  padding: 28px;
}

.is-light .glass-card {
  background: #ffffff;
  border-color: #e2e8f0;
  box-shadow: 0 8px 24px rgba(15, 23, 42, 0.06);
}

.identity-card {
  display: flex;
  flex-direction: column;
  align-items: center;
  text-align: center;
}

.avatar-ring {
  position: relative;
  width: 96px;
  height: 96px;
  border-radius: 50%;
  padding: 3px;
  background: linear-gradient(135deg, #38bdf8, #2563eb);
  box-shadow: 0 8px 26px rgba(56, 189, 248, 0.35);
  margin-bottom: 14px;
}

.avatar-ring.admin {
  background: linear-gradient(135deg, #facc15, #38bdf8, #2563eb);
}

.avatar-img,
.avatar-monogram {
  width: 100%;
  height: 100%;
  border-radius: 50%;
  display: grid;
  place-items: center;
  object-fit: cover;
  background: linear-gradient(145deg, #0ea5e9, #1d4ed8);
  color: #ffffff;
  font-size: 36px;
  font-weight: 700;
}

.online-dot {
  position: absolute;
  right: 5px;
  bottom: 5px;
  width: 16px;
  height: 16px;
  border-radius: 50%;
  background: #22c55e;
  border: 3px solid #0b2442;
}

.is-light .online-dot {
  border-color: #ffffff;
}

.id-name {
  margin: 0;
  font-size: 22px;
  font-weight: 700;
}

.id-username {
  margin-top: 4px;
  font-size: 13px;
  color: rgba(183, 238, 255, 0.78);
}

.is-light .id-username {
  color: #64748b;
}

.id-badges {
  display: flex;
  gap: 8px;
  margin: 14px 0 20px;
}

.role-pill,
.state-pill {
  padding: 3px 10px;
  border-radius: 999px;
  font-size: 12px;
  font-weight: 600;
}

.role-pill {
  background: rgba(56, 189, 248, 0.18);
  border: 1px solid rgba(56, 189, 248, 0.45);
  color: #bae6fd;
}

.role-pill.super {
  background: rgba(250, 204, 21, 0.16);
  border-color: rgba(250, 204, 21, 0.55);
  color: #fde68a;
}

.state-pill {
  background: rgba(34, 197, 94, 0.16);
  border: 1px solid rgba(34, 197, 94, 0.45);
  color: #86efac;
}

.is-light .role-pill {
  background: #eff6ff;
  color: #1d4ed8;
}

.is-light .role-pill.super {
  background: #fef9c3;
  color: #a16207;
}

.is-light .state-pill {
  background: #ecfdf5;
  color: #15803d;
}

.id-meta {
  width: 100%;
  margin: 0 0 22px;
  padding: 16px 0 0;
  border-top: 1px solid rgba(183, 238, 255, 0.16);
  display: grid;
  gap: 12px;
  text-align: left;
}

.is-light .id-meta {
  border-top-color: #e2e8f0;
}

.id-meta dt {
  font-size: 12px;
  color: rgba(183, 238, 255, 0.65);
  margin-bottom: 2px;
}

.is-light .id-meta dt {
  color: #64748b;
}

.id-meta dd {
  margin: 0;
  font-size: 13px;
  font-weight: 500;
}

.days-hint {
  color: #7dd3fc;
}

.id-actions {
  width: 100%;
}

.glass-btn {
  width: 100%;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  height: 40px;
  border-radius: 10px;
  border: 1px solid rgba(183, 238, 255, 0.35);
  background: linear-gradient(135deg, rgba(37, 99, 235, 0.85), rgba(14, 165, 233, 0.85));
  color: #ffffff;
  font-size: 14px;
  font-weight: 600;
  cursor: pointer;
  transition: transform 0.2s, box-shadow 0.2s;
}

.glass-btn:hover {
  transform: translateY(-1px);
  box-shadow: 0 8px 24px rgba(14, 165, 233, 0.36);
}

.card-head {
  margin-bottom: 22px;
  padding-bottom: 16px;
  border-bottom: 1px solid rgba(183, 238, 255, 0.16);
}

.is-light .card-head {
  border-bottom-color: #e2e8f0;
}

.card-head-title {
  display: flex;
  align-items: flex-start;
  gap: 12px;
}

.card-head-title .el-icon {
  font-size: 22px;
  color: #38bdf8;
  margin-top: 2px;
}

.card-head-title h2 {
  margin: 0;
  font-size: 19px;
}

.card-head-title p {
  margin: 4px 0 0;
  font-size: 13px;
  color: rgba(183, 238, 255, 0.72);
}

.is-light .card-head-title p {
  color: #64748b;
}

.form-grid-2 {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 14px 20px;
}

.form-footer {
  margin-top: 20px;
  display: flex;
  justify-content: flex-end;
  gap: 12px;
}

@media (max-width: 860px) {
  .profile-main {
    grid-template-columns: 1fr;
  }
  .form-grid-2 {
    grid-template-columns: 1fr;
  }
  .brand-chip span {
    display: none;
  }
}
</style>
