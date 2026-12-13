<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref } from 'vue';
import { Key, Link, Search, Setting, Star, SwitchButton, User } from '@element-plus/icons-vue';
import type { PortalThemeProps } from '../types';
import AsyncError from '../../components/AsyncError.vue';
import defaultPortalBg from './assets/portal-bg.jpg';

const props = defineProps<PortalThemeProps>();
const emit = defineEmits<{
  launch: [subsystemId: string, shortcutId?: string];
  openAdmin: [];
  openProfile: [];
  openDefaultSystem: [];
  openPassword: [];
  logout: [];
}>();

const keyword = ref('');
const menuOpen = ref(false);
const menuRef = ref<HTMLElement | null>(null);
let closeTimer: number | null = null;

const isVideo = computed(
  () => props.theme.portal_bg_type === 'video' && Boolean(props.theme.portal_bg_url),
);

const effectiveBgUrl = computed(() => props.theme.portal_bg_url || defaultPortalBg);

const imageStyle = computed(() =>
  !isVideo.value
    ? {
        backgroundImage: `url(${effectiveBgUrl.value})`,
        backgroundSize: 'cover',
        backgroundPosition: 'center',
        backgroundAttachment: 'fixed',
      }
    : {},
);

const avatarLetter = computed(() =>
  (props.user.display_name || props.user.username || 'U').trim().slice(0, 1).toUpperCase(),
);

const totalShortcuts = computed(() =>
  props.subsystems.reduce((sum, s) => sum + s.shortcuts.length, 0),
);

const filteredSubsystems = computed(() => {
  const kw = keyword.value.trim().toLowerCase();
  if (!kw) return props.subsystems;
  return props.subsystems.filter(
    (sub) =>
      sub.name.toLowerCase().includes(kw) ||
      sub.app_code.toLowerCase().includes(kw) ||
      (sub.description || '').toLowerCase().includes(kw) ||
      sub.shortcuts.some((sc) => sc.name.toLowerCase().includes(kw)),
  );
});

function formatTime(iso: string | null | undefined): string {
  if (!iso) return '—';
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return d.toLocaleString('zh-CN', { hour12: false });
}

function openMenu() {
  if (closeTimer) {
    window.clearTimeout(closeTimer);
    closeTimer = null;
  }
  menuOpen.value = true;
}

function scheduleClose() {
  if (closeTimer) window.clearTimeout(closeTimer);
  closeTimer = window.setTimeout(() => {
    menuOpen.value = false;
  }, 160);
}

function runAction(action: 'profile' | 'admin' | 'default' | 'password' | 'logout') {
  menuOpen.value = false;
  if (action === 'profile') emit('openProfile');
  else if (action === 'admin' && props.user.is_super_admin) emit('openAdmin');
  else if (action === 'default') emit('openDefaultSystem');
  else if (action === 'password') emit('openPassword');
  else if (action === 'logout') emit('logout');
}

function handleDocClick(e: MouseEvent) {
  if (!menuOpen.value) return;
  if (menuRef.value && !menuRef.value.contains(e.target as Node)) {
    menuOpen.value = false;
  }
}

onMounted(() => document.addEventListener('click', handleDocClick));
onUnmounted(() => {
  document.removeEventListener('click', handleDocClick);
  if (closeTimer) window.clearTimeout(closeTimer);
});
</script>

<template>
  <div class="le-portal" :style="imageStyle">
    <video
      v-if="isVideo"
      class="le-bg-video"
      :src="effectiveBgUrl"
      autoplay
      muted
      loop
      playsinline
    />
    <div v-if="theme.portal_bg_url" class="le-bg-scrim" />

    <header class="le-header">
      <div class="le-brand">
        <div class="le-brand-logo">
          <img src="/apple-touch-icon.png" alt="Logo" />
        </div>
        <div>
          <strong>{{ branding.portal_title || '领数云开放平台' }}</strong>
          <small>统一身份认证门户</small>
        </div>
      </div>

      <div class="le-search-wrap">
        <el-input
          v-model="keyword"
          clearable
          placeholder="搜索业务系统或快捷菜单..."
          :prefix-icon="Search"
        />
      </div>

      <div
        ref="menuRef"
        class="le-user-menu-wrap"
        @mouseenter="openMenu"
        @mouseleave="scheduleClose"
      >
        <div class="le-user-pill" :class="{ open: menuOpen }">
          <button
            type="button"
            class="le-head-avatar"
            :class="{ super: user.is_super_admin }"
            title="点击进入个人信息"
            @click.stop="menuOpen ? runAction('profile') : (menuOpen = true)"
          >
            <img v-if="user.avatar_url" :src="user.avatar_url" alt="" />
            <span v-else>{{ avatarLetter }}</span>
            <span class="le-online-dot" />
          </button>

          <button
            type="button"
            class="le-head-meta"
            @click.stop="menuOpen = !menuOpen"
          >
            <span class="le-head-name">{{ user.display_name || user.username }}</span>
            <span class="le-head-role" :class="{ super: user.is_super_admin }">
              {{ user.is_super_admin ? '超级管理员' : user.department || '普通用户' }}
            </span>
          </button>
        </div>

        <transition name="le-pop">
          <div v-show="menuOpen" class="le-dropdown">
            <button type="button" class="le-dp-head" @click="runAction('profile')">
              <div class="le-dp-ava" :class="{ super: user.is_super_admin }">
                <img v-if="user.avatar_url" :src="user.avatar_url" alt="" />
                <span v-else>{{ avatarLetter }}</span>
              </div>
              <div class="le-dp-info">
                <strong>{{ user.display_name || user.username }}</strong>
                <small>@{{ user.username }}</small>
              </div>
              <span class="le-dp-link">个人中心 →</span>
            </button>

            <ul class="le-dp-list">
              <li>
                <button type="button" @click="runAction('profile')">
                  <el-icon><User /></el-icon>
                  <span>个人信息</span>
                </button>
              </li>
              <li v-if="user.is_super_admin">
                <button type="button" class="admin-item" @click="runAction('admin')">
                  <el-icon><Setting /></el-icon>
                  <span>管理控制台</span>
                  <span class="le-super-tag">超管</span>
                </button>
              </li>
              <li>
                <button type="button" @click="runAction('default')">
                  <el-icon><Star /></el-icon>
                  <span>设置默认系统</span>
                </button>
              </li>
              <li>
                <button type="button" @click="runAction('password')">
                  <el-icon><Key /></el-icon>
                  <span>修改登录密码</span>
                </button>
              </li>
              <li class="le-dp-div" />
              <li>
                <button type="button" class="danger-item" @click="runAction('logout')">
                  <el-icon><SwitchButton /></el-icon>
                  <span>退出登录</span>
                </button>
              </li>
            </ul>
          </div>
        </transition>
      </div>
    </header>

    <div class="le-workspace" v-loading="loading">
      <!-- Distinct Left Profile & Quick Settings Rail -->
      <aside class="le-profile-rail">
        <div class="le-profile-card">
          <button
            type="button"
            class="le-avatar-circle"
            :class="{ super: user.is_super_admin }"
            title="点击进入个人中心"
            @click="emit('openProfile')"
          >
            <img v-if="user.avatar_url" :src="user.avatar_url" alt="" />
            <span v-else>{{ avatarLetter }}</span>
          </button>

          <h2>{{ user.display_name || user.username }}</h2>
          <code class="le-user-code">@{{ user.username }}</code>

          <div class="le-role-row">
            <span class="le-role-chip" :class="{ super: user.is_super_admin }">
              {{ user.is_super_admin ? '超级管理员' : '普通用户' }}
            </span>
          </div>
          <p v-if="user.department || user.job_title" class="le-dept">
            {{ [user.department, user.job_title].filter(Boolean).join(' · ') }}
          </p>

          <div class="le-login-meta">
            <div><span>最近登录</span><strong>{{ formatTime(user.last_login_at) }}</strong></div>
            <div><span>登录 IP</span><strong>{{ user.last_login_ip || '—' }}</strong></div>
          </div>

          <div class="le-rail-actions">
            <button
              v-if="user.is_super_admin"
              type="button"
              class="le-rail-btn primary"
              @click="emit('openAdmin')"
            >
              <el-icon><Setting /></el-icon>
              <span>进入管理控制台</span>
            </button>
            <button type="button" class="le-rail-btn" @click="emit('openProfile')">
              <el-icon><User /></el-icon>
              <span>个人基本信息</span>
            </button>
            <button type="button" class="le-rail-btn" @click="emit('openDefaultSystem')">
              <el-icon><Star /></el-icon>
              <span>设置默认进入系统</span>
            </button>
            <button type="button" class="le-rail-btn" @click="emit('openPassword')">
              <el-icon><Key /></el-icon>
              <span>修改登录密码</span>
            </button>
          </div>
        </div>
      </aside>

      <!-- Right Main App Directory -->
      <main class="le-content">
        <el-alert
          v-if="expiringWarning"
          type="warning"
          :title="expiringWarning"
          show-icon
          :closable="false"
          style="margin-bottom: 18px"
        >
          <template #default>
            <el-button type="warning" link @click="emit('openPassword')">立即修改密码 →</el-button>
          </template>
        </el-alert>

        <AsyncError v-if="error" :message="error" style="margin-bottom: 18px" />

        <div class="le-section-head">
          <div>
            <h1>应用工作台</h1>
            <p>点击下方已授权业务系统或快捷菜单，免密直达目标工作空间</p>
          </div>
          <div class="le-stat-badges">
            <span>{{ subsystems.length }} 个系统</span>
            <span>{{ totalShortcuts }} 个快捷入口</span>
          </div>
        </div>

        <el-empty
          v-if="!loading && filteredSubsystems.length === 0"
          :description="keyword.trim() ? '未找到匹配的业务系统或快捷入口' : '暂无可用业务系统'"
        />

        <div v-else class="le-app-list">
          <article v-for="sub in filteredSubsystems" :key="sub.id" class="le-app-card">
            <div class="le-app-row">
              <div class="le-app-icon">
                <img v-if="sub.icon_url" :src="sub.icon_url" :alt="sub.name" />
                <span v-else>{{ sub.name.slice(0, 2) }}</span>
              </div>
              <div class="le-app-meta">
                <div class="le-app-title-line">
                  <h3>{{ sub.name }}</h3>
                  <el-tag v-if="user.default_subsystem_id === sub.id" type="success" size="small">
                    默认入口
                  </el-tag>
                </div>
                <p>{{ sub.description || '支持标准 CAS 3.0 统一身份认证进入。' }}</p>
              </div>
              <el-button
                type="primary"
                class="le-enter-btn"
                :loading="launchingId === sub.id"
                @click="emit('launch', sub.id)"
              >
                进入系统 →
              </el-button>
            </div>

            <div v-if="sub.shortcuts.length" class="le-shortcut-bar">
              <button
                v-for="sc in sub.shortcuts"
                :key="sc.id"
                type="button"
                class="le-sc-chip"
                :disabled="launchingId === sc.id"
                @click="emit('launch', sub.id, sc.id)"
              >
                <img v-if="sc.icon_url" :src="sc.icon_url" :alt="sc.name" />
                <el-icon v-else><Link /></el-icon>
                <span>{{ sc.name }}</span>
              </button>
            </div>
          </article>
        </div>
      </main>
    </div>

    <footer class="le-footer">
      主办单位：{{ branding.copyright || '成都领数云科技有限公司' }}
      <span v-if="branding.support_text"> · 技术支持：{{ branding.support_text }}</span>
    </footer>
  </div>
</template>

<style scoped>
.le-portal {
  position: relative;
  min-height: 100dvh;
  display: flex;
  flex-direction: column;
  color-scheme: light;
  color: #0f172a;
  background-color: #f3f7fc;
  isolation: isolate;
  --el-bg-color: #ffffff;
  --el-fill-color-blank: #ffffff;
  --el-text-color-primary: #0f172a;
  --el-text-color-regular: #334155;
  --el-text-color-secondary: #64748b;
  --el-border-color: #cbd5e1;
}

.le-bg-video {
  position: fixed;
  inset: 0;
  width: 100%;
  height: 100%;
  object-fit: cover;
  z-index: -2;
}

.le-bg-scrim {
  position: fixed;
  inset: 0;
  z-index: -1;
  background: rgba(243, 247, 252, 0.72);
  backdrop-filter: blur(4px);
}

.le-header {
  position: sticky;
  top: 0;
  z-index: 40;
  height: 68px;
  padding: 0 32px;
  background: rgba(255, 255, 255, 0.88);
  backdrop-filter: blur(14px);
  border-bottom: 1px solid rgba(226, 232, 240, 0.9);
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 20px;
}

.le-brand {
  display: flex;
  align-items: center;
  gap: 12px;
  min-width: 0;
}

.le-brand-logo {
  width: 38px;
  height: 38px;
  border-radius: 10px;
  padding: 4px;
  background: #ffffff;
  border: 1px solid #e2e8f0;
  box-shadow: 0 2px 8px rgba(37, 99, 235, 0.1);
  display: grid;
  place-items: center;
  flex-shrink: 0;
}

.le-brand-logo img {
  width: 100%;
  height: 100%;
  object-fit: contain;
}

.le-brand strong {
  display: block;
  font-size: 16px;
  color: #0f172a;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.le-brand small {
  color: #64748b;
  font-size: 12px;
}

.le-search-wrap {
  width: 310px;
  max-width: 100%;
}

/* Header User Pill & Dropdown */
.le-user-menu-wrap {
  position: relative;
}

.le-user-pill {
  display: inline-flex;
  align-items: center;
  gap: 10px;
  padding: 4px 14px 4px 5px;
  border-radius: 999px;
  background: #f8fafc;
  border: 1px solid #e2e8f0;
  transition: border-color 0.2s, box-shadow 0.2s;
}

.le-user-pill:hover,
.le-user-pill.open {
  border-color: #93c5fd;
  box-shadow: 0 4px 14px rgba(37, 99, 235, 0.1);
}

.le-head-avatar {
  position: relative;
  width: 34px;
  height: 34px;
  padding: 2px;
  border: none;
  border-radius: 50%;
  background: linear-gradient(135deg, #2563eb, #0ea5e9);
  cursor: pointer;
}

.le-head-avatar.super {
  background: linear-gradient(135deg, #f59e0b, #2563eb);
}

.le-head-avatar img,
.le-head-avatar span:first-child {
  width: 100%;
  height: 100%;
  border-radius: 50%;
  object-fit: cover;
  display: grid;
  place-items: center;
  background: linear-gradient(135deg, #2563eb, #0ea5e9);
  color: #ffffff;
  font-weight: 700;
  font-size: 14px;
}

.le-online-dot {
  position: absolute;
  right: 0;
  bottom: 0;
  width: 9px;
  height: 9px;
  border-radius: 50%;
  background: #22c55e;
  border: 2px solid #ffffff;
}

.le-head-meta {
  border: none;
  background: transparent;
  padding: 0;
  text-align: left;
  cursor: pointer;
  display: flex;
  flex-direction: column;
}

.le-head-name {
  font-size: 13.5px;
  font-weight: 600;
  color: #0f172a;
}

.le-head-role {
  font-size: 11px;
  color: #64748b;
}

.le-head-role.super {
  color: #b45309;
  font-weight: 600;
}

.le-dropdown {
  position: absolute;
  top: calc(100% + 10px);
  right: 0;
  width: 244px;
  border-radius: 14px;
  padding: 6px;
  background: #ffffff;
  border: 1px solid #e2e8f0;
  box-shadow: 0 18px 40px rgba(15, 23, 42, 0.14);
}

.le-dp-head {
  width: 100%;
  border: 1px solid #e2e8f0;
  border-radius: 10px;
  background: #f8fafc;
  padding: 10px;
  margin-bottom: 6px;
  display: flex;
  align-items: center;
  gap: 10px;
  text-align: left;
  cursor: pointer;
  transition: background 0.16s;
}

.le-dp-head:hover {
  background: #eff6ff;
  border-color: #bfdbfe;
}

.le-dp-ava {
  width: 36px;
  height: 36px;
  border-radius: 50%;
  overflow: hidden;
  display: grid;
  place-items: center;
  background: linear-gradient(135deg, #2563eb, #0ea5e9);
  color: #ffffff;
  font-weight: 700;
  flex-shrink: 0;
}

.le-dp-ava img {
  width: 100%;
  height: 100%;
  object-fit: cover;
}

.le-dp-info {
  flex: 1;
  min-width: 0;
}

.le-dp-info strong {
  display: block;
  font-size: 13px;
  color: #0f172a;
}

.le-dp-info small {
  font-size: 11.5px;
  color: #64748b;
}

.le-dp-link {
  font-size: 11px;
  color: #2563eb;
  white-space: nowrap;
}

.le-dp-list {
  margin: 0;
  padding: 0;
  list-style: none;
  display: grid;
  gap: 2px;
}

.le-dp-list li button {
  width: 100%;
  border: none;
  border-radius: 8px;
  background: transparent;
  padding: 9px 10px;
  color: #334155;
  font-size: 13px;
  display: flex;
  align-items: center;
  gap: 9px;
  cursor: pointer;
  transition: background 0.15s;
}

.le-dp-list li button:hover {
  background: #f1f5f9;
  color: #0f172a;
}

.le-dp-list li button.admin-item {
  color: #1d4ed8;
  font-weight: 600;
}

.le-super-tag {
  margin-left: auto;
  font-size: 10.5px;
  padding: 1px 6px;
  border-radius: 999px;
  background: #fef3c7;
  color: #b45309;
  border: 1px solid #fcd34d;
}

.le-dp-div {
  height: 1px;
  margin: 4px 8px;
  background: #e2e8f0;
}

.le-dp-list li button.danger-item {
  color: #dc2626;
}

.le-dp-list li button.danger-item:hover {
  background: #fef2f2;
}

.le-pop-enter-active,
.le-pop-leave-active {
  transition: opacity 0.18s ease, transform 0.2s ease;
}
.le-pop-enter-from,
.le-pop-leave-to {
  opacity: 0;
  transform: translateY(-6px) scale(0.97);
}

/* Workspace Layout */
.le-workspace {
  flex: 1;
  width: 100%;
  max-width: 1260px;
  margin: 0 auto;
  padding: 28px 24px 44px;
  display: grid;
  grid-template-columns: 292px minmax(0, 1fr);
  gap: 24px;
  align-items: start;
}

.le-profile-card {
  background: rgba(255, 255, 255, 0.92);
  backdrop-filter: blur(12px);
  border: 1px solid rgba(226, 232, 240, 0.9);
  border-radius: 18px;
  padding: 26px 22px;
  text-align: center;
  box-shadow: 0 8px 24px rgba(15, 23, 42, 0.05);
}

.le-avatar-circle {
  width: 72px;
  height: 72px;
  margin: 0 auto 12px;
  padding: 3px;
  border: none;
  border-radius: 50%;
  background: linear-gradient(135deg, #2563eb, #0ea5e9);
  cursor: pointer;
  display: grid;
  place-items: center;
  box-shadow: 0 8px 20px rgba(37, 99, 235, 0.2);
  transition: transform 0.2s;
}

.le-avatar-circle.super {
  background: linear-gradient(135deg, #f59e0b, #2563eb);
}

.le-avatar-circle:hover {
  transform: scale(1.05);
}

.le-avatar-circle img,
.le-avatar-circle span {
  width: 100%;
  height: 100%;
  border-radius: 50%;
  object-fit: cover;
  display: grid;
  place-items: center;
  background: linear-gradient(135deg, #2563eb, #0ea5e9);
  color: #ffffff;
  font-size: 26px;
  font-weight: 700;
}

.le-profile-card h2 {
  margin: 0 0 3px;
  font-size: 18px;
  color: #0f172a;
}

.le-user-code {
  font-size: 12px;
  color: #64748b;
}

.le-role-row {
  margin-top: 10px;
}

.le-role-chip {
  display: inline-block;
  font-size: 11.5px;
  font-weight: 600;
  padding: 2px 10px;
  border-radius: 999px;
  background: #eff6ff;
  color: #1d4ed8;
  border: 1px solid #bfdbfe;
}

.le-role-chip.super {
  background: #fef3c7;
  color: #b45309;
  border-color: #fcd34d;
}

.le-dept {
  margin: 8px 0 0;
  font-size: 13px;
  color: #475569;
}

.le-login-meta {
  margin-top: 16px;
  padding: 12px;
  border-radius: 10px;
  background: #f8fafc;
  border: 1px solid #e2e8f0;
  text-align: left;
  display: grid;
  gap: 8px;
  font-size: 12px;
}

.le-login-meta > div {
  display: flex;
  justify-content: space-between;
  gap: 8px;
}

.le-login-meta span {
  color: #64748b;
}

.le-login-meta strong {
  color: #334155;
  font-weight: 500;
}

.le-rail-actions {
  margin-top: 18px;
  padding-top: 16px;
  border-top: 1px solid #e2e8f0;
  display: grid;
  gap: 8px;
}

.le-rail-btn {
  width: 100%;
  display: flex;
  align-items: center;
  gap: 9px;
  padding: 10px 12px;
  border-radius: 10px;
  border: 1px solid #e2e8f0;
  background: #f8fafc;
  color: #334155;
  font-size: 13px;
  font-weight: 500;
  cursor: pointer;
  transition: background 0.16s, border-color 0.16s, color 0.16s;
}

.le-rail-btn:hover {
  background: #eff6ff;
  border-color: #93c5fd;
  color: #1d4ed8;
}

.le-rail-btn.primary {
  background: linear-gradient(135deg, #2563eb, #1d4ed8);
  border-color: transparent;
  color: #ffffff;
  box-shadow: 0 6px 16px rgba(37, 99, 235, 0.22);
}

.le-rail-btn.primary:hover {
  background: linear-gradient(135deg, #1d4ed8, #1e40af);
  color: #ffffff;
}

/* Right App Directory */
.le-section-head {
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 12px;
  margin-bottom: 18px;
}

.le-section-head h1 {
  margin: 0;
  font-size: 22px;
  color: #0f172a;
}

.le-section-head p {
  margin: 4px 0 0;
  font-size: 13px;
  color: #64748b;
}

.le-stat-badges {
  display: flex;
  gap: 8px;
}

.le-stat-badges span {
  font-size: 12px;
  font-weight: 600;
  color: #1e40af;
  padding: 4px 10px;
  border-radius: 999px;
  background: rgba(255, 255, 255, 0.9);
  border: 1px solid #dbeafe;
}

.le-app-list {
  display: grid;
  gap: 15px;
}

.le-app-card {
  background: rgba(255, 255, 255, 0.92);
  backdrop-filter: blur(12px);
  border: 1px solid rgba(226, 232, 240, 0.95);
  border-radius: 16px;
  padding: 20px 22px;
  box-shadow: 0 4px 16px rgba(15, 23, 42, 0.04);
  transition: border-color 0.22s, box-shadow 0.22s, transform 0.22s;
}

.le-app-card:hover {
  border-color: #93c5fd;
  box-shadow: 0 12px 28px rgba(37, 99, 235, 0.09);
  transform: translateY(-2px);
}

.le-app-row {
  display: flex;
  align-items: center;
  gap: 16px;
}

.le-app-icon {
  width: 52px;
  height: 52px;
  border-radius: 13px;
  background: linear-gradient(135deg, #1d4ed8, #0284c7);
  color: #ffffff;
  font-weight: 700;
  padding: 7px;
  display: grid;
  place-items: center;
  overflow: hidden;
  flex-shrink: 0;
  box-shadow: 0 6px 14px rgba(2, 132, 199, 0.24);
}

.le-app-icon img {
  width: 100%;
  height: 100%;
  object-fit: contain;
}

.le-app-meta {
  flex: 1;
  min-width: 0;
}

.le-app-title-line {
  display: flex;
  align-items: center;
  gap: 8px;
}

.le-app-meta h3 {
  margin: 0;
  font-size: 16.5px;
  color: #0f172a;
}

.le-app-meta p {
  margin: 4px 0 0;
  font-size: 13px;
  color: #64748b;
}

.le-enter-btn {
  border: none;
  background: linear-gradient(135deg, #2563eb, #1d4ed8);
  font-weight: 600;
}

.le-shortcut-bar {
  margin-top: 14px;
  padding-top: 12px;
  border-top: 1px dashed #e2e8f0;
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
}

.le-sc-label {
  font-size: 12px;
  color: #64748b;
}

.le-sc-chip {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 5px 11px 5px 6px;
  border-radius: 9px;
  border: 1px solid #dbeafe;
  background: #f0f7ff;
  color: #1d4ed8;
  font-size: 12.5px;
  font-weight: 500;
  cursor: pointer;
  transition: background 0.16s, border-color 0.16s, transform 0.16s;
}

.le-sc-chip:hover {
  background: #dbeafe;
  border-color: #93c5fd;
  transform: translateY(-1px);
}

.le-sc-chip img {
  width: 18px;
  height: 18px;
  border-radius: 5px;
  object-fit: cover;
}

.le-footer {
  padding: 16px;
  text-align: center;
  font-size: 12px;
  color: #64748b;
  border-top: 1px solid rgba(226, 232, 240, 0.85);
  background: rgba(255, 255, 255, 0.72);
}

@media (max-width: 860px) {
  .le-workspace {
    grid-template-columns: 1fr;
  }
  .le-search-wrap {
    display: none;
  }
  .le-head-meta {
    display: none;
  }
}
</style>
