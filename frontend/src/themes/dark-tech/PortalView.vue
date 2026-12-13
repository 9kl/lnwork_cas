<script setup lang="ts">
import { computed, onMounted, onUnmounted, reactive, ref } from 'vue';
import { ArrowDown, Key, Link, Menu, Search, Setting, Star, SwitchButton, User } from '@element-plus/icons-vue';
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
const expandedIds = reactive<Record<string, boolean>>({});
let closeTimer: number | null = null;

function toggleShortcuts(subId: string) {
  expandedIds[subId] = !expandedIds[subId];
}

function isShortcutsOpen(sub: PortalThemeProps['subsystems'][number]): boolean {
  if (expandedIds[sub.id]) return true;
  const kw = keyword.value.trim().toLowerCase();
  return Boolean(kw && sub.shortcuts.some((sc) => sc.name.toLowerCase().includes(kw)));
}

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
  <div class="dt-portal" :style="imageStyle">
    <video
      v-if="isVideo"
      class="dt-bg-video"
      :src="effectiveBgUrl"
      autoplay
      muted
      loop
      playsinline
    />
    <div class="dt-bg-scrim" />

    <header class="dt-header">
      <div class="dt-header-brand">
        <div class="dt-logo-box">
          <img src="/apple-touch-icon.png" alt="Logo" />
        </div>
        <div>
          <strong>{{ branding.portal_title || '领数云开放平台' }}</strong>
          <small>统一身份认证门户</small>
        </div>
      </div>

      <div class="dt-search-wrap">
        <el-input
          v-model="keyword"
          clearable
          placeholder="搜索业务系统或快捷菜单..."
          :prefix-icon="Search"
        />
      </div>

      <div
        ref="menuRef"
        class="dt-user-menu-wrap"
        @mouseenter="openMenu"
        @mouseleave="scheduleClose"
      >
        <div class="dt-user-pill" :class="{ open: menuOpen }">
          <button
            type="button"
            class="dt-user-avatar"
            :class="{ super: user.is_super_admin }"
            title="点击进入个人信息"
            @click.stop="menuOpen ? runAction('profile') : (menuOpen = true)"
          >
            <img v-if="user.avatar_url" :src="user.avatar_url" alt="" />
            <span v-else>{{ avatarLetter }}</span>
            <span class="dt-online-dot" />
          </button>

          <button
            type="button"
            class="dt-user-meta"
            @click.stop="menuOpen = !menuOpen"
          >
            <span class="dt-user-name">{{ user.display_name || user.username }}</span>
            <span class="dt-user-role" :class="{ super: user.is_super_admin }">
              {{ user.is_super_admin ? '超级管理员' : user.department || '普通用户' }}
            </span>
          </button>
        </div>

        <transition name="dt-pop">
          <div v-show="menuOpen" class="dt-dropdown">
            <button type="button" class="dt-dp-head" @click="runAction('profile')">
              <div class="dt-dp-ava" :class="{ super: user.is_super_admin }">
                <img v-if="user.avatar_url" :src="user.avatar_url" alt="" />
                <span v-else>{{ avatarLetter }}</span>
              </div>
              <div class="dt-dp-info">
                <strong>{{ user.display_name || user.username }}</strong>
                <small>@{{ user.username }}</small>
              </div>
              <span class="dt-dp-link">个人中心 →</span>
            </button>

            <ul class="dt-dp-list">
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
                  <span class="dt-super-badge">超管</span>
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
              <li class="dt-dp-div" />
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

    <main class="dt-main" v-loading="loading">
      <el-alert
        v-if="expiringWarning"
        type="warning"
        :title="expiringWarning"
        show-icon
        :closable="false"
        style="margin-bottom: 20px"
      >
        <template #default>
          <el-button type="warning" link @click="emit('openPassword')">立即修改密码 →</el-button>
        </template>
      </el-alert>

      <AsyncError v-if="error" :message="error" style="margin-bottom: 20px" />

      <section class="dt-welcome-bar">
        <div>
          <h1>欢迎回来，{{ user.display_name || user.username }}</h1>
          <p class="dt-welcome-sub">
            <el-icon style="vertical-align: -2px"><User /></el-icon>
            {{ user.username }}
            <span v-if="user.department"> · {{ user.department }}</span>
            <span v-if="user.job_title"> · {{ user.job_title }}</span>
          </p>
        </div>

        <div class="dt-kpi-strip">
          <div class="dt-kpi">
            <strong>{{ subsystems.length }}</strong>
            <span>接入子系统</span>
          </div>
          <div class="dt-kpi">
            <strong>{{ totalShortcuts }}</strong>
            <span>快捷直达</span>
          </div>
          <div class="dt-kpi status">
            <strong>{{ expiringWarning ? '临期提醒' : '安全正常' }}</strong>
            <span>账号状态</span>
          </div>
        </div>
      </section>

      <section>
        <div class="dt-section-head">
          <h2>已接入业务系统</h2>
          <span v-if="keyword.trim()">匹配 {{ filteredSubsystems.length }} / {{ subsystems.length }} 个系统</span>
        </div>

        <el-empty
          v-if="!loading && filteredSubsystems.length === 0"
          :description="keyword.trim() ? '未找到匹配的业务系统或快捷菜单' : '暂无已配置的业务系统'"
        />
        <div v-else class="dt-grid">
          <article v-for="sub in filteredSubsystems" :key="sub.id" class="dt-sub-card">
            <div class="dt-sub-top">
              <div class="dt-avatar">
                <img v-if="sub.icon_url" :src="sub.icon_url" :alt="sub.name" />
                <span v-else>{{ sub.name.slice(0, 2) }}</span>
              </div>
              <div class="dt-sub-info">
                <div class="dt-sub-title-row">
                  <h3>{{ sub.name }}</h3>
                  <el-tag v-if="user.default_subsystem_id === sub.id" type="success" size="small">
                    默认
                  </el-tag>
                </div>
                <code>{{ sub.app_code }}</code>
              </div>
              <button
                v-if="sub.shortcuts.length"
                type="button"
                class="dt-menu-toggle"
                :class="{ active: isShortcutsOpen(sub) }"
                :aria-expanded="isShortcutsOpen(sub)"
                @click="toggleShortcuts(sub.id)"
              >
                <el-icon><Menu /></el-icon>
                <span>快捷菜单</span>
                <span class="dt-menu-count">{{ sub.shortcuts.length }}</span>
                <el-icon class="dt-menu-arrow"><ArrowDown /></el-icon>
              </button>
            </div>

            <p class="dt-sub-desc">
              {{ sub.description || '支持标准 CAS 3.0 统一单点登录与单点登出认证接入。' }}
            </p>

            <transition name="dt-expand">
              <div v-if="sub.shortcuts.length && isShortcutsOpen(sub)" class="dt-shortcuts">
                <button
                  v-for="sc in sub.shortcuts"
                  :key="sc.id"
                  type="button"
                  class="dt-pill"
                  :disabled="launchingId === sc.id"
                  @click="emit('launch', sub.id, sc.id)"
                >
                  <img v-if="sc.icon_url" :src="sc.icon_url" :alt="sc.name" class="dt-pill-icon" />
                  <el-icon v-else><Link /></el-icon>
                  <span>{{ sc.name }}</span>
                </button>
              </div>
            </transition>

            <div class="dt-sub-footer">
              <el-button
                type="primary"
                class="dt-enter-btn"
                :loading="launchingId === sub.id"
                @click="emit('launch', sub.id)"
              >
                单点登录进入 →
              </el-button>
            </div>
          </article>
        </div>
      </section>
    </main>

    <footer class="dt-footer">
      主办单位：{{ branding.copyright || '成都领数云科技有限公司' }}
      <span v-if="branding.support_text"> · 技术支持：{{ branding.support_text }}</span>
    </footer>
  </div>
</template>

<style scoped>
.dt-portal {
  position: relative;
  min-height: 100dvh;
  display: flex;
  flex-direction: column;
  background-color: #070e1d;
  isolation: isolate;
}

.dt-bg-video {
  position: fixed;
  inset: 0;
  width: 100%;
  height: 100%;
  object-fit: cover;
  z-index: -2;
}

.dt-bg-scrim {
  position: fixed;
  inset: 0;
  z-index: -1;
  background: linear-gradient(180deg, rgba(7, 14, 29, 0.42), rgba(7, 14, 29, 0.72));
  pointer-events: none;
}

.dt-header {
  position: sticky;
  top: 0;
  z-index: 40;
  height: 70px;
  padding: 0 28px;
  border-bottom: 1px solid rgba(148, 163, 184, 0.16);
  background: rgba(11, 18, 34, 0.76);
  backdrop-filter: blur(18px) saturate(150%);
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 20px;
}

.dt-header-brand {
  display: flex;
  align-items: center;
  gap: 12px;
  min-width: 0;
}

.dt-logo-box {
  width: 38px;
  height: 38px;
  border-radius: 10px;
  padding: 5px;
  background: rgba(255, 255, 255, 0.94);
  display: grid;
  place-items: center;
  flex-shrink: 0;
}

.dt-logo-box img {
  width: 100%;
  height: 100%;
  object-fit: contain;
}

.dt-header-brand strong {
  display: block;
  font-size: 16px;
  color: #f8fafc;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.dt-header-brand small {
  display: block;
  font-size: 11.5px;
  color: #94a3b8;
}

.dt-search-wrap {
  width: 320px;
  max-width: 100%;
}

/* User Avatar Dropdown */
.dt-user-menu-wrap {
  position: relative;
}

.dt-user-pill {
  display: inline-flex;
  align-items: center;
  gap: 10px;
  padding: 4px 14px 4px 5px;
  border-radius: 999px;
  background: rgba(30, 41, 59, 0.72);
  border: 1px solid rgba(148, 163, 184, 0.28);
  transition: border-color 0.2s, background 0.2s;
}

.dt-user-pill:hover,
.dt-user-pill.open {
  border-color: rgba(96, 165, 250, 0.65);
  background: rgba(30, 41, 59, 0.92);
}

.dt-user-avatar {
  position: relative;
  width: 36px;
  height: 36px;
  padding: 2px;
  border: none;
  border-radius: 50%;
  background: linear-gradient(135deg, #3b82f6, #0ea5e9);
  cursor: pointer;
}

.dt-user-avatar.super {
  background: linear-gradient(135deg, #facc15, #38bdf8, #2563eb);
}

.dt-user-avatar img,
.dt-user-avatar span:first-child {
  width: 100%;
  height: 100%;
  border-radius: 50%;
  object-fit: cover;
  display: grid;
  place-items: center;
  background: linear-gradient(145deg, #2563eb, #0284c7);
  color: #ffffff;
  font-weight: 700;
  font-size: 14px;
}

.dt-online-dot {
  position: absolute;
  right: 0;
  bottom: 0;
  width: 9px;
  height: 9px;
  border-radius: 50%;
  background: #22c55e;
  border: 2px solid #0f172a;
}

.dt-user-meta {
  border: none;
  background: transparent;
  padding: 0;
  text-align: left;
  cursor: pointer;
  display: flex;
  flex-direction: column;
}

.dt-user-name {
  font-size: 13.5px;
  font-weight: 600;
  color: #f8fafc;
  max-width: 120px;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.dt-user-role {
  font-size: 11px;
  color: #94a3b8;
}

.dt-user-role.super {
  color: #fde68a;
}

.dt-dropdown {
  position: absolute;
  top: calc(100% + 10px);
  right: 0;
  width: 244px;
  border-radius: 14px;
  padding: 6px;
  background: rgba(15, 23, 42, 0.94);
  backdrop-filter: blur(20px);
  border: 1px solid rgba(148, 163, 184, 0.25);
  box-shadow: 0 20px 44px rgba(0, 0, 0, 0.55);
}

.dt-dp-head {
  width: 100%;
  border: 1px solid rgba(148, 163, 184, 0.16);
  border-radius: 10px;
  background: rgba(30, 41, 59, 0.65);
  padding: 10px;
  margin-bottom: 6px;
  display: flex;
  align-items: center;
  gap: 10px;
  text-align: left;
  cursor: pointer;
  transition: background 0.18s;
}

.dt-dp-head:hover {
  background: rgba(51, 65, 85, 0.85);
}

.dt-dp-ava {
  width: 36px;
  height: 36px;
  border-radius: 50%;
  overflow: hidden;
  display: grid;
  place-items: center;
  background: linear-gradient(145deg, #2563eb, #0284c7);
  color: #ffffff;
  font-weight: 700;
  border: 2px solid rgba(96, 165, 250, 0.5);
  flex-shrink: 0;
}

.dt-dp-ava.super {
  border-color: #facc15;
}

.dt-dp-ava img {
  width: 100%;
  height: 100%;
  object-fit: cover;
}

.dt-dp-info {
  flex: 1;
  min-width: 0;
}

.dt-dp-info strong {
  display: block;
  font-size: 13px;
  color: #f8fafc;
}

.dt-dp-info small {
  font-size: 11.5px;
  color: #94a3b8;
}

.dt-dp-link {
  font-size: 11px;
  color: #60a5fa;
  white-space: nowrap;
}

.dt-dp-list {
  margin: 0;
  padding: 0;
  list-style: none;
  display: grid;
  gap: 2px;
}

.dt-dp-list li button {
  width: 100%;
  border: none;
  border-radius: 8px;
  background: transparent;
  padding: 9px 10px;
  color: #e2e8f0;
  font-size: 13px;
  display: flex;
  align-items: center;
  gap: 9px;
  cursor: pointer;
  transition: background 0.16s;
}

.dt-dp-list li button:hover {
  background: rgba(59, 130, 246, 0.18);
  color: #ffffff;
}

.dt-dp-list li button.admin-item {
  color: #fde68a;
  font-weight: 600;
}

.dt-super-badge {
  margin-left: auto;
  font-size: 10.5px;
  padding: 1px 6px;
  border-radius: 999px;
  background: rgba(250, 204, 21, 0.18);
  border: 1px solid rgba(250, 204, 21, 0.45);
}

.dt-dp-div {
  height: 1px;
  margin: 4px 8px;
  background: rgba(148, 163, 184, 0.18);
}

.dt-dp-list li button.danger-item {
  color: #fca5a5;
}

.dt-dp-list li button.danger-item:hover {
  background: rgba(239, 68, 68, 0.18);
}

.dt-pop-enter-active,
.dt-pop-leave-active {
  transition: opacity 0.18s ease, transform 0.2s ease;
}
.dt-pop-enter-from,
.dt-pop-leave-to {
  opacity: 0;
  transform: translateY(-6px) scale(0.97);
}

/* Main Content */
.dt-main {
  flex: 1;
  width: 100%;
  max-width: 1240px;
  margin: 0 auto;
  padding: 30px 24px 44px;
}

.dt-welcome-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 20px;
  margin-bottom: 28px;
  padding: 22px 26px;
  border-radius: 16px;
  background: linear-gradient(
    135deg,
    rgba(22, 34, 62, 0.72),
    rgba(13, 22, 42, 0.8)
  );
  backdrop-filter: blur(16px);
  border: 1px solid rgba(147, 197, 253, 0.18);
}

.dt-welcome-bar h1 {
  font-size: 24px;
  margin: 0 0 6px;
  color: #f8fafc;
}

.dt-welcome-sub {
  margin: 0;
  font-size: 13.5px;
  color: #94a3b8;
}

.dt-kpi-strip {
  display: flex;
  gap: 14px;
}

.dt-kpi {
  min-width: 96px;
  padding: 10px 14px;
  border-radius: 12px;
  background: rgba(15, 23, 42, 0.68);
  border: 1px solid rgba(148, 163, 184, 0.16);
  text-align: center;
}

.dt-kpi strong {
  display: block;
  font-size: 18px;
  color: #60a5fa;
  margin-bottom: 2px;
}

.dt-kpi.status strong {
  font-size: 14px;
  color: #4ade80;
  line-height: 24px;
}

.dt-kpi span {
  font-size: 11.5px;
  color: #94a3b8;
}

.dt-section-head {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  margin-bottom: 16px;
}

.dt-section-head h2 {
  margin: 0;
  font-size: 17px;
  color: #f1f5f9;
}

.dt-section-head span {
  font-size: 12.5px;
  color: #94a3b8;
}

.dt-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(310px, 1fr));
  gap: 20px;
  align-items: start;
}

.dt-sub-card {
  position: relative;
  background: linear-gradient(
    155deg,
    rgba(20, 31, 56, 0.78),
    rgba(12, 20, 38, 0.86)
  );
  backdrop-filter: blur(14px);
  border: 1px solid rgba(148, 163, 184, 0.2);
  border-radius: 16px;
  padding: 22px;
  display: flex;
  flex-direction: column;
  gap: 14px;
  box-shadow: 0 12px 30px rgba(0, 0, 0, 0.28);
  transition: border-color 0.24s ease, transform 0.28s cubic-bezier(0.22, 1, 0.36, 1), box-shadow 0.28s ease;
}

.dt-sub-card:hover {
  border-color: rgba(56, 189, 248, 0.62);
  transform: translateY(-4px);
  box-shadow:
    0 20px 44px rgba(0, 0, 0, 0.42),
    0 0 24px rgba(56, 189, 248, 0.14);
}

.dt-sub-top {
  display: flex;
  align-items: center;
  gap: 13px;
}

.dt-avatar {
  width: 50px;
  height: 50px;
  border-radius: 13px;
  padding: 7px;
  background: linear-gradient(135deg, #1d4ed8, #0284c7);
  display: grid;
  place-items: center;
  color: #fff;
  font-weight: 600;
  overflow: hidden;
  flex-shrink: 0;
  box-shadow: 0 6px 16px rgba(14, 165, 233, 0.28);
}

.dt-avatar img {
  width: 100%;
  height: 100%;
  object-fit: contain;
}

.dt-sub-info {
  min-width: 0;
  flex: 1;
}

.dt-sub-title-row {
  display: flex;
  align-items: center;
  gap: 6px;
}

.dt-sub-info h3 {
  margin: 0;
  font-size: 16.5px;
  color: #f8fafc;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.dt-sub-info code {
  font-size: 12px;
  color: #94a3b8;
}

.dt-menu-toggle {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  padding: 5px 9px;
  border-radius: 9px;
  border: 1px solid rgba(148, 163, 184, 0.28);
  background: rgba(15, 23, 42, 0.64);
  color: #cbd5e1;
  font-size: 12px;
  font-weight: 500;
  cursor: pointer;
  flex-shrink: 0;
  transition: border-color 0.2s, background 0.2s, color 0.2s;
}

.dt-menu-toggle:hover,
.dt-menu-toggle.active {
  border-color: rgba(56, 189, 248, 0.7);
  background: rgba(30, 58, 138, 0.45);
  color: #e0f2fe;
}

.dt-menu-count {
  min-width: 18px;
  height: 18px;
  padding: 0 5px;
  border-radius: 999px;
  background: rgba(56, 189, 248, 0.2);
  color: #7dd3fc;
  font-size: 11px;
  font-weight: 600;
  display: inline-grid;
  place-items: center;
}

.dt-menu-arrow {
  font-size: 12px;
  transition: transform 0.22s ease;
}

.dt-menu-toggle.active .dt-menu-arrow {
  transform: rotate(180deg);
}

.dt-sub-desc {
  margin: 0;
  font-size: 13px;
  color: #94a3b8;
  line-height: 1.65;
  min-height: 40px;
}

.dt-shortcuts {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  padding: 12px;
  border-radius: 12px;
  background: rgba(8, 15, 30, 0.56);
  border: 1px solid rgba(56, 189, 248, 0.22);
}

.dt-expand-enter-active,
.dt-expand-leave-active {
  transition: opacity 0.2s ease, transform 0.22s ease;
}
.dt-expand-enter-from,
.dt-expand-leave-to {
  opacity: 0;
  transform: translateY(-6px);
}

.dt-pill {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 5px 10px 5px 6px;
  border-radius: 9px;
  border: 1px solid rgba(148, 163, 184, 0.22);
  background: rgba(15, 23, 42, 0.66);
  color: #bae6fd;
  font-size: 12px;
  cursor: pointer;
  transition: border-color 0.2s, background 0.2s, transform 0.2s;
}

.dt-pill:hover {
  border-color: #38bdf8;
  background: rgba(30, 58, 138, 0.45);
  color: #ffffff;
  transform: translateY(-1px);
}

.dt-pill-icon {
  width: 18px;
  height: 18px;
  border-radius: 5px;
  object-fit: cover;
}

.dt-sub-footer {
  margin-top: auto;
  padding-top: 4px;
}

.dt-enter-btn {
  width: 100%;
  border: none;
  background: linear-gradient(135deg, #2563eb, #0ea5e9);
  font-weight: 600;
}

.dt-footer {
  text-align: center;
  padding: 16px;
  font-size: 12px;
  color: #94a3b8;
  border-top: 1px solid rgba(148, 163, 184, 0.14);
  background: rgba(7, 14, 29, 0.55);
}

@media (max-width: 760px) {
  .dt-search-wrap {
    display: none;
  }
  .dt-user-meta {
    display: none;
  }
}
</style>
