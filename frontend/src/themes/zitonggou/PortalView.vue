<script setup lang="ts">
import { computed, onMounted, onUnmounted, reactive, ref } from 'vue';
import type { PortalThemeProps } from '../types';
import suiningLogo from './assets/suining-logo.jpg';

const props = defineProps<PortalThemeProps>();
const emit = defineEmits<{
  launch: [subsystemId: string, shortcutId?: string];
  openAdmin: [];
  openProfile: [];
  openDefaultSystem: [];
  openPassword: [];
  logout: [];
}>();

const menuOpen = ref(false);
const hideOverlay = ref(false);
const menuContainerRef = ref<HTMLElement | null>(null);
let closeTimer: number | null = null;

interface CardTiltState {
  active: boolean;
  mx: number;
  my: number;
  rx: number;
  ry: number;
}

const cardStates = reactive<Record<string, CardTiltState>>({});

function getCardState(id: string): CardTiltState {
  if (!cardStates[id]) {
    cardStates[id] = { active: false, mx: 50, my: 30, rx: 0, ry: 0 };
  }
  return cardStates[id];
}

function handleCardMove(id: string, e: MouseEvent) {
  const target = e.currentTarget as HTMLElement | null;
  if (!target) return;
  const rect = target.getBoundingClientRect();
  const px = (e.clientX - rect.left) / rect.width;
  const py = (e.clientY - rect.top) / rect.height;
  const st = getCardState(id);
  st.active = true;
  st.mx = Math.max(0, Math.min(100, px * 100));
  st.my = Math.max(0, Math.min(100, py * 100));
  // Subtle physical 3D tilt (max ±7deg)
  st.rx = (0.5 - py) * 12;
  st.ry = (px - 0.5) * 14;
}

function handleCardLeave(id: string) {
  const st = getCardState(id);
  st.active = false;
  st.rx = 0;
  st.ry = 0;
}

function cardStyle(id: string) {
  const st = cardStates[id];
  if (!st || !st.active) {
    return {
      '--mx': `${st?.mx ?? 50}%`,
      '--my': `${st?.my ?? 25}%`,
      '--glow-opacity': '0',
      transform: 'perspective(950px) rotateX(0deg) rotateY(0deg) translateY(0px) scale(1)',
    };
  }
  return {
    '--mx': `${st.mx}%`,
    '--my': `${st.my}%`,
    '--glow-opacity': '1',
    transform: `perspective(950px) rotateX(${st.rx.toFixed(2)}deg) rotateY(${st.ry.toFixed(2)}deg) translateY(-10px) scale(1.035)`,
  };
}

function openMenu() {
  if (closeTimer) {
    window.clearTimeout(closeTimer);
    closeTimer = null;
  }
  menuOpen.value = true;
}

function scheduleCloseMenu() {
  if (closeTimer) window.clearTimeout(closeTimer);
  closeTimer = window.setTimeout(() => {
    menuOpen.value = false;
  }, 180);
}

function handleDocClick(e: MouseEvent) {
  if (!menuOpen.value) return;
  const el = menuContainerRef.value;
  if (el && !el.contains(e.target as Node)) {
    menuOpen.value = false;
  }
}

function runMenuAction(action: 'profile' | 'admin' | 'default' | 'password' | 'logout') {
  menuOpen.value = false;
  if (action === 'profile') emit('openProfile');
  else if (action === 'admin' && props.user.is_super_admin) emit('openAdmin');
  else if (action === 'default') emit('openDefaultSystem');
  else if (action === 'password') emit('openPassword');
  else if (action === 'logout') emit('logout');
}

onMounted(() => {
  document.addEventListener('click', handleDocClick);
});

onUnmounted(() => {
  document.removeEventListener('click', handleDocClick);
  if (closeTimer) window.clearTimeout(closeTimer);
});

const avatarLetter = computed(() => {
  const raw = (props.user.display_name || props.user.username || 'U').trim();
  return raw.slice(0, 1).toUpperCase();
});

const userRoleText = computed(() => {
  if (props.user.is_super_admin) return '超级管理员';
  if (props.user.department) return props.user.department;
  return '普通用户';
});

const effectivePortalUrl = computed(
  () => props.theme.portal_bg_url || '/assets/backgrounds/zitonggou-portal-video.mp4',
);
const isVideo = computed(() => {
  if (props.theme.portal_bg_url) return props.theme.portal_bg_type === 'video';
  return true;
});

const fallbackBgStyle = computed(() => {
  const img = !isVideo.value
    ? effectivePortalUrl.value
    : '/assets/backgrounds/zitonggou-portal-bg.jpg';
  return {
    backgroundImage: `url(${img})`,
    backgroundRepeat: 'no-repeat',
    backgroundSize: 'cover',
    backgroundPosition: 'center',
  };
});

const shortcutGroups = computed(() =>
  props.subsystems.filter((sub) => sub.shortcuts.length > 0),
);
</script>

<template>
  <div class="ztg-home" :style="fallbackBgStyle">
    <video
      v-if="isVideo"
      class="ztg-video-bg"
      :src="effectivePortalUrl"
      autoplay
      muted
      loop
      playsinline
    />
    <div class="ztg-video-scrim" :class="{ clear: hideOverlay }" />

    <!-- Password expiry warning toast bar -->
    <div v-if="expiringWarning && !hideOverlay" class="ztg-warn-banner">
      <span>{{ expiringWarning }}</span>
      <button type="button" @click="emit('openPassword')">立即修改密码 →</button>
    </div>

    <!-- Top-right Liquid-Glass Avatar & User Menu -->
    <div
      ref="menuContainerRef"
      class="ztg-menu-container"
      :class="{ hidden: hideOverlay }"
      @mouseenter="openMenu"
      @mouseleave="scheduleCloseMenu"
    >
      <div class="ztg-user-pill" :class="{ open: menuOpen }">
        <button
          type="button"
          class="ztg-avatar-btn"
          :class="{ super: user.is_super_admin }"
          title="点击进入个人信息 / 查看菜单"
          @click.stop="menuOpen ? runMenuAction('profile') : (menuOpen = true)"
        >
          <img
            v-if="user.avatar_url"
            :src="user.avatar_url"
            :alt="user.display_name || user.username"
            class="ztg-avatar-img"
          />
          <span v-else class="ztg-avatar-monogram">{{ avatarLetter }}</span>
          <span class="ztg-avatar-status" />
        </button>

        <button
          type="button"
          class="ztg-user-info-btn"
          @click.stop="menuOpen = !menuOpen"
        >
          <span class="ztg-user-name">{{ user.display_name || user.username }}</span>
          <span class="ztg-user-role" :class="{ super: user.is_super_admin }">
            {{ userRoleText }}
          </span>
        </button>

        <button
          type="button"
          class="ztg-chevron-btn"
          aria-label="展开用户菜单"
          @click.stop="menuOpen = !menuOpen"
        >
          <svg viewBox="0 0 20 20" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2">
            <path d="M5 7.5L10 12.5L15 7.5" stroke-linecap="round" stroke-linejoin="round" />
          </svg>
        </button>
      </div>

      <transition name="ztg-pop">
        <div v-show="menuOpen" class="ztg-dropdown">
          <!-- Clickable mini profile header -->
          <button
            type="button"
            class="ztg-dropdown-profile"
            @click="runMenuAction('profile')"
          >
            <div class="ztg-dp-avatar" :class="{ super: user.is_super_admin }">
              <img v-if="user.avatar_url" :src="user.avatar_url" alt="" />
              <span v-else>{{ avatarLetter }}</span>
            </div>
            <div class="ztg-dp-meta">
              <div class="ztg-dp-name">{{ user.display_name || user.username }}</div>
              <div class="ztg-dp-sub">@{{ user.username }}</div>
            </div>
            <span class="ztg-dp-arrow">个人中心 →</span>
          </button>

          <ul class="ztg-dropdown-list">
            <li>
              <button type="button" @click="runMenuAction('profile')">
                <span class="ztg-mi-icon">
                  <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.8">
                    <circle cx="12" cy="8" r="4" />
                    <path d="M4 20c1.6-3.8 4.5-5.5 8-5.5s6.4 1.7 8 5.5" stroke-linecap="round" />
                  </svg>
                </span>
                <span>个人信息</span>
              </button>
            </li>

            <!-- Strictly Super-Admin only entry -->
            <li v-if="user.is_super_admin">
              <button type="button" class="admin-item" @click="runMenuAction('admin')">
                <span class="ztg-mi-icon">
                  <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.8">
                    <circle cx="12" cy="12" r="3" />
                    <path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 1 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 0 1-4 0v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 1 1-2.83-2.83l.06-.06A1.65 1.65 0 0 0 4.68 15a1.65 1.65 0 0 0-1.51-1H3a2 2 0 0 1 0-4h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 1 1 2.83-2.83l.06.06A1.65 1.65 0 0 0 9 4.68a1.65 1.65 0 0 0 1-1.51V3a2 2 0 0 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 1 1 2.83 2.83l-.06.06A1.65 1.65 0 0 0 19.4 9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 0 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1z" />
                  </svg>
                </span>
                <span>管理控制台</span>
                <span class="ztg-admin-tag">超管</span>
              </button>
            </li>

            <li>
              <button type="button" @click="runMenuAction('default')">
                <span class="ztg-mi-icon">
                  <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.8">
                    <polygon points="12 2 15.1 8.3 22 9.3 17 14.1 18.2 21 12 17.8 5.8 21 7 14.1 2 9.3 8.9 8.3 12 2" stroke-linejoin="round" />
                  </svg>
                </span>
                <span>设置默认系统</span>
              </button>
            </li>

            <li>
              <button type="button" @click="runMenuAction('password')">
                <span class="ztg-mi-icon">
                  <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.8">
                    <rect x="4" y="11" width="16" height="9" rx="2" />
                    <path d="M8 11V7a4 4 0 0 1 8 0v4" />
                  </svg>
                </span>
                <span>修改登录密码</span>
              </button>
            </li>

            <li class="ztg-divider" />

            <li>
              <button type="button" class="danger-item" @click="runMenuAction('logout')">
                <span class="ztg-mi-icon">
                  <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.8">
                    <path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4" stroke-linecap="round" />
                    <polyline points="16 17 21 12 16 7" stroke-linecap="round" stroke-linejoin="round" />
                    <line x1="21" y1="12" x2="9" y2="12" stroke-linecap="round" />
                  </svg>
                </span>
                <span>退出登录</span>
              </button>
            </li>
          </ul>
        </div>
      </transition>
    </div>

    <!-- Center showcase -->
    <div class="ztg-main-wrap" :class="{ hidden: hideOverlay }" v-loading="loading">
      <div class="ztg-hero-header">
        <img :src="suiningLogo" alt="Logo" class="ztg-hero-logo" />
        <span class="ztg-hero-title">
          {{ branding.portal_title || '遂宁市梓桐沟水库全生命周期管理平台' }}
        </span>
      </div>

      <div v-if="error" class="ztg-error-box">{{ error }}</div>

      <!-- Liquid-Glass Subsystem Navigation Cards -->
      <div class="ztg-services">
        <button
          v-for="sub in subsystems"
          :key="sub.id"
          type="button"
          class="ztg-service-card"
          :class="{ hovered: cardStates[sub.id]?.active, launching: launchingId === sub.id }"
          :style="cardStyle(sub.id)"
          :disabled="launchingId === sub.id"
          @mousemove="handleCardMove(sub.id, $event)"
          @mouseleave="handleCardLeave(sub.id)"
          @click="emit('launch', sub.id)"
        >
          <!-- Liquid glass dynamic specular sheen + rim refraction -->
          <span class="ztg-liquid-sheen" aria-hidden="true" />
          <span class="ztg-liquid-border" aria-hidden="true" />

          <span v-if="user.default_subsystem_id === sub.id" class="ztg-default-badge">
            默认
          </span>

          <div class="ztg-card-icon-wrap">
            <img v-if="sub.icon_url" :src="sub.icon_url" :alt="sub.name" />
            <span v-else class="ztg-card-fallback">{{ sub.name.slice(0, 2) }}</span>
          </div>

          <span class="ztg-card-label">{{ sub.name }}</span>
          <span class="ztg-card-enter">
            {{ launchingId === sub.id ? '正在进入...' : '点击进入 →' }}
          </span>
        </button>
      </div>

      <!-- Liquid-Glass Grouped Shortcut Dock -->
      <div v-if="shortcutGroups.length" class="ztg-shortcuts">
        <div v-for="sub in shortcutGroups" :key="sub.id" class="ztg-shortcut-group">
          <div class="ztg-shortcut-title">{{ sub.name }}</div>
          <div class="ztg-shortcut-items">
            <button
              v-for="sc in sub.shortcuts"
              :key="sc.id"
              type="button"
              class="ztg-shortcut-item"
              :disabled="launchingId === sc.id"
              @click="emit('launch', sub.id, sc.id)"
            >
              <img v-if="sc.icon_url" :src="sc.icon_url" :alt="sc.name" />
              <span>{{ sc.name }}</span>
            </button>
          </div>
        </div>
      </div>
    </div>

    <!-- Bottom-right eye visibility toggle -->
    <button
      type="button"
      class="ztg-vis-toggle"
      :class="{ off: hideOverlay }"
      :title="hideOverlay ? '显示界面' : '隐藏界面欣赏实景'"
      @click="hideOverlay = !hideOverlay"
    >
      👁
    </button>

    <footer class="ztg-footer">
      <div>主办单位：{{ branding.copyright || '遂宁市船山区水利局' }}</div>
      <div v-if="branding.support_text">技术支持：{{ branding.support_text }}</div>
    </footer>
  </div>
</template>

<style scoped>
.ztg-home {
  position: relative;
  min-height: 100dvh;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: flex-start;
  padding: clamp(86px, 13.5vh, 148px) 24px 78px;
  font-family: 'Microsoft YaHei', sans-serif;
  overflow: hidden;
  isolation: isolate;
}

.ztg-video-bg {
  position: fixed;
  top: 50%;
  left: 50%;
  min-width: 100%;
  min-height: 100%;
  width: auto;
  height: auto;
  transform: translate(-50%, -50%);
  object-fit: cover;
  z-index: -2;
}

.ztg-video-scrim {
  position: fixed;
  inset: 0;
  z-index: -1;
  background: radial-gradient(
    ellipse at 50% 42%,
    rgba(6, 28, 52, 0.02) 0%,
    rgba(4, 18, 36, 0.18) 100%
  );
  transition: opacity 0.45s ease;
  pointer-events: none;
}

.ztg-video-scrim.clear {
  opacity: 0;
}

.ztg-warn-banner {
  position: fixed;
  top: 18px;
  left: 50%;
  transform: translateX(-50%);
  z-index: 1200;
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 8px 18px;
  border-radius: 999px;
  background: rgba(120, 53, 15, 0.84);
  backdrop-filter: blur(12px);
  border: 1px solid rgba(251, 191, 36, 0.65);
  color: #fef3c7;
  font-size: 13px;
}

.ztg-warn-banner button {
  border: none;
  background: transparent;
  color: #fde047;
  font-weight: 600;
  cursor: pointer;
}

/* ---- Top-right Liquid-Glass Avatar Capsule & Dropdown ---- */
.ztg-menu-container {
  position: fixed;
  top: 20px;
  right: 26px;
  z-index: 1100;
  transition: opacity 0.4s ease, transform 0.4s ease;
}

.ztg-user-pill {
  display: inline-flex;
  align-items: center;
  gap: 10px;
  padding: 5px 12px 5px 6px;
  border-radius: 999px;
  background: linear-gradient(
    135deg,
    rgba(24, 36, 48, 0.26),
    rgba(14, 22, 32, 0.34)
  );
  backdrop-filter: blur(12px) saturate(135%);
  -webkit-backdrop-filter: blur(12px) saturate(135%);
  border: 1px solid rgba(255, 255, 255, 0.32);
  box-shadow:
    0 8px 24px rgba(0, 0, 0, 0.2),
    inset 0 1px 1px rgba(255, 255, 255, 0.42);
  transition: border-color 0.25s ease, box-shadow 0.25s ease, background 0.25s ease;
}

.ztg-user-pill:hover,
.ztg-user-pill.open {
  border-color: rgba(255, 255, 255, 0.56);
  background: linear-gradient(
    135deg,
    rgba(28, 40, 52, 0.34),
    rgba(16, 24, 34, 0.42)
  );
  box-shadow:
    0 10px 28px rgba(0, 0, 0, 0.26),
    inset 0 1px 1px rgba(255, 255, 255, 0.52);
}

.ztg-avatar-btn {
  position: relative;
  width: 40px;
  height: 40px;
  padding: 2px;
  border-radius: 50%;
  border: none;
  background: linear-gradient(135deg, #38bdf8, #2563eb);
  cursor: pointer;
  flex-shrink: 0;
  transition: transform 0.22s ease;
}

.ztg-avatar-btn.super {
  background: linear-gradient(135deg, #facc15, #38bdf8, #2563eb);
}

.ztg-avatar-btn:hover {
  transform: scale(1.06);
}

.ztg-avatar-img,
.ztg-avatar-monogram {
  width: 100%;
  height: 100%;
  border-radius: 50%;
  object-fit: cover;
  display: grid;
  place-items: center;
  background: linear-gradient(145deg, #0ea5e9, #1d4ed8);
  color: #ffffff;
  font-size: 16px;
  font-weight: 700;
}

.ztg-avatar-status {
  position: absolute;
  right: 1px;
  bottom: 1px;
  width: 10px;
  height: 10px;
  border-radius: 50%;
  background: #22c55e;
  border: 2px solid #0b2c4e;
}

.ztg-user-info-btn {
  border: none;
  background: transparent;
  padding: 0;
  text-align: left;
  display: flex;
  flex-direction: column;
  gap: 1px;
  max-width: 138px;
  cursor: pointer;
}

.ztg-user-name {
  font-size: 14px;
  font-weight: 600;
  color: #f0f9ff;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.ztg-user-role {
  font-size: 11px;
  color: rgba(186, 230, 253, 0.85);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.ztg-user-role.super {
  color: #fde68a;
}

.ztg-chevron-btn {
  border: none;
  background: transparent;
  color: rgba(224, 247, 255, 0.88);
  padding: 4px;
  display: grid;
  place-items: center;
  cursor: pointer;
  transition: transform 0.24s ease;
}

.ztg-user-pill.open .ztg-chevron-btn {
  transform: rotate(180deg);
}

.ztg-dropdown {
  position: absolute;
  top: calc(100% + 10px);
  right: 0;
  width: 248px;
  border-radius: 16px;
  background: linear-gradient(
    155deg,
    rgba(24, 34, 44, 0.42),
    rgba(14, 22, 30, 0.52)
  );
  backdrop-filter: blur(14px) saturate(130%);
  -webkit-backdrop-filter: blur(14px) saturate(130%);
  border: 1px solid rgba(255, 255, 255, 0.28);
  box-shadow:
    0 16px 40px rgba(0, 0, 0, 0.32),
    inset 0 1px 1px rgba(255, 255, 255, 0.36);
  overflow: hidden;
  padding: 6px;
}

.ztg-dropdown-profile {
  width: 100%;
  border: none;
  border-radius: 12px;
  padding: 10px;
  margin-bottom: 6px;
  background: rgba(255, 255, 255, 0.08);
  border: 1px solid rgba(255, 255, 255, 0.16);
  display: flex;
  align-items: center;
  gap: 10px;
  cursor: pointer;
  text-align: left;
  transition: background 0.2s, border-color 0.2s;
}

.ztg-dropdown-profile:hover {
  background: rgba(255, 255, 255, 0.16);
  border-color: rgba(255, 255, 255, 0.34);
}

.ztg-dp-avatar {
  width: 38px;
  height: 38px;
  border-radius: 50%;
  overflow: hidden;
  flex-shrink: 0;
  display: grid;
  place-items: center;
  background: linear-gradient(145deg, #0ea5e9, #1d4ed8);
  color: #ffffff;
  font-weight: 700;
  font-size: 16px;
  border: 2px solid rgba(183, 238, 255, 0.45);
}

.ztg-dp-avatar.super {
  border-color: #facc15;
}

.ztg-dp-avatar img {
  width: 100%;
  height: 100%;
  object-fit: cover;
}

.ztg-dp-meta {
  flex: 1;
  min-width: 0;
}

.ztg-dp-name {
  font-size: 13.5px;
  font-weight: 700;
  color: #ffffff;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.ztg-dp-sub {
  font-size: 11.5px;
  color: rgba(186, 230, 253, 0.78);
}

.ztg-dp-arrow {
  font-size: 11px;
  color: #7dd3fc;
  white-space: nowrap;
}

.ztg-dropdown-list {
  margin: 0;
  padding: 0;
  list-style: none;
  display: grid;
  gap: 2px;
}

.ztg-dropdown-list li button {
  width: 100%;
  border: none;
  border-radius: 10px;
  background: transparent;
  padding: 9px 11px;
  color: #f8fafc;
  font-size: 13.5px;
  text-shadow: 0 1px 4px rgba(0, 0, 0, 0.55);
  display: flex;
  align-items: center;
  gap: 10px;
  cursor: pointer;
  transition: background 0.18s ease, color 0.18s ease;
}

.ztg-dropdown-list li button:hover {
  background: rgba(255, 255, 255, 0.14);
  color: #ffffff;
}

.ztg-mi-icon {
  display: inline-flex;
  color: rgba(226, 240, 255, 0.88);
}

.ztg-dropdown-list li button.admin-item {
  color: #fde68a;
  font-weight: 600;
}

.ztg-dropdown-list li button.admin-item .ztg-mi-icon {
  color: #facc15;
}

.ztg-admin-tag {
  margin-left: auto;
  font-size: 10.5px;
  padding: 1px 6px;
  border-radius: 999px;
  background: rgba(250, 204, 21, 0.2);
  border: 1px solid rgba(250, 204, 21, 0.5);
  color: #fde68a;
}

.ztg-divider {
  height: 1px;
  margin: 4px 8px;
  background: rgba(183, 238, 255, 0.16);
}

.ztg-dropdown-list li button.danger-item {
  color: #fca5a5;
}

.ztg-dropdown-list li button.danger-item .ztg-mi-icon {
  color: #f87171;
}

.ztg-dropdown-list li button.danger-item:hover {
  background: rgba(239, 68, 68, 0.22);
  color: #fee2e2;
}

.ztg-pop-enter-active,
.ztg-pop-leave-active {
  transition: opacity 0.2s ease, transform 0.22s cubic-bezier(0.22, 1, 0.36, 1);
}
.ztg-pop-enter-from,
.ztg-pop-leave-to {
  opacity: 0;
  transform: translateY(-6px) scale(0.97);
}

/* ---- Main Center Showcase ---- */
.ztg-main-wrap {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: clamp(2rem, 3.6vh, 3.2rem);
  width: 100%;
  max-width: 1560px;
  transition: opacity 0.45s ease, transform 0.45s ease;
}

.ztg-main-wrap.hidden,
.ztg-menu-container.hidden {
  opacity: 0;
  transform: scale(0.95);
  pointer-events: none;
}

.ztg-hero-header {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 16px;
}

.ztg-hero-logo {
  width: 72px;
  height: 72px;
  border-radius: 50%;
  object-fit: cover;
  border: 2px solid rgba(183, 238, 255, 0.58);
  box-shadow: 0 6px 22px rgba(0, 0, 0, 0.42);
}

.ztg-hero-title {
  font-size: clamp(26px, 3.1vw, 54px);
  font-weight: 700;
  color: #c2f2ff;
  text-shadow:
    0 4px 18px rgba(0, 14, 34, 0.55),
    0 0 28px rgba(56, 189, 248, 0.28);
  letter-spacing: 0.03em;
}

.ztg-error-box {
  padding: 10px 16px;
  border-radius: 10px;
  background: rgba(185, 28, 28, 0.72);
  color: #fff;
}

/* ---- Liquid Glass Subsystem Cards ---- */
.ztg-services {
  display: flex;
  justify-content: center;
  flex-wrap: wrap;
  gap: clamp(22px, 3.2vw, 52px);
  margin-top: clamp(3.6rem, 8.5vh, 6.8rem);
}

.ztg-service-card {
  width: clamp(220px, 16.5vw, 294px);
  height: clamp(228px, 17vw, 302px);
  padding: 22px 16px;
  border-radius: 34px;
  border: 1px solid rgba(220, 248, 255, 0.42);
  background: linear-gradient(
    158deg,
    rgba(255, 255, 255, 0.14) 0%,
    rgba(56, 168, 214, 0.11) 52%,
    rgba(14, 64, 102, 0.08) 100%
  );
  backdrop-filter: blur(7px) saturate(145%) brightness(1.04);
  -webkit-backdrop-filter: blur(7px) saturate(145%) brightness(1.04);
  box-shadow:
    0 12px 32px rgba(0, 16, 36, 0.22),
    inset 0 1.5px 1.5px rgba(255, 255, 255, 0.62),
    inset 0 -2px 10px rgba(102, 232, 255, 0.14);
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 12px;
  cursor: pointer;
  position: relative;
  overflow: hidden;
  transform-style: preserve-3d;
  will-change: transform;
  transition:
    transform 0.58s cubic-bezier(0.22, 1, 0.36, 1),
    background 0.35s ease,
    border-color 0.35s ease,
    box-shadow 0.4s ease;
}

.ztg-service-card.hovered {
  transition:
    transform 0.12s ease-out,
    background 0.3s ease,
    border-color 0.3s ease,
    box-shadow 0.35s ease;
  background: linear-gradient(
    158deg,
    rgba(42, 184, 224, 0.24) 0%,
    rgba(18, 112, 162, 0.17) 55%,
    rgba(140, 236, 255, 0.12) 100%
  );
  backdrop-filter: blur(9px) saturate(165%) brightness(1.06);
  -webkit-backdrop-filter: blur(9px) saturate(165%) brightness(1.06);
  border-color: rgba(210, 250, 255, 0.78);
  box-shadow:
    0 22px 48px rgba(0, 148, 204, 0.28),
    0 0 28px rgba(56, 212, 255, 0.22),
    inset 0 2px 1.5px rgba(255, 255, 255, 0.78),
    inset 0 -3px 14px rgba(34, 211, 238, 0.26);
}

/* Rising liquid water waves inside glass block */
.ztg-service-card::before,
.ztg-service-card::after {
  content: '';
  position: absolute;
  left: -50%;
  width: 200%;
  height: 200%;
  border-radius: 42%;
  transition: top 0.85s cubic-bezier(0.22, 1, 0.36, 1);
  pointer-events: none;
  z-index: 0;
}

.ztg-service-card::before {
  top: 118%;
  background: rgba(34, 211, 238, 0.17);
  animation: ztg-wave-slow 7s linear infinite;
}

.ztg-service-card::after {
  top: 122%;
  background: rgba(125, 236, 255, 0.12);
  animation: ztg-wave-fast 4.6s linear infinite;
}

.ztg-service-card:hover::before {
  top: 44%;
}

.ztg-service-card:hover::after {
  top: 50%;
}

@keyframes ztg-wave-slow {
  0% {
    transform: rotate(0deg);
  }
  100% {
    transform: rotate(360deg);
  }
}

@keyframes ztg-wave-fast {
  0% {
    transform: rotate(0deg);
  }
  100% {
    transform: rotate(-360deg);
  }
}

/* Pointer-tracking liquid specular highlight */
.ztg-liquid-sheen {
  position: absolute;
  inset: 0;
  z-index: 1;
  pointer-events: none;
  opacity: var(--glow-opacity, 0);
  transition: opacity 0.35s ease;
  background: radial-gradient(
    220px circle at var(--mx, 50%) var(--my, 25%),
    rgba(255, 255, 255, 0.36),
    rgba(125, 236, 255, 0.16) 42%,
    transparent 74%
  );
}

/* Top liquid-glass lens curve reflection */
.ztg-liquid-border {
  position: absolute;
  top: -36%;
  left: -18%;
  width: 136%;
  height: 62%;
  border-radius: 50%;
  background: linear-gradient(
    180deg,
    rgba(255, 255, 255, 0.24) 0%,
    rgba(255, 255, 255, 0.04) 70%,
    transparent 100%
  );
  pointer-events: none;
  z-index: 1;
}

.ztg-default-badge {
  position: absolute;
  top: 14px;
  right: 16px;
  z-index: 3;
  padding: 2px 9px;
  border-radius: 999px;
  font-size: 11px;
  font-weight: 600;
  color: #ecfeff;
  background: rgba(14, 165, 233, 0.5);
  border: 1px solid rgba(186, 244, 255, 0.55);
  backdrop-filter: blur(8px);
}

.ztg-card-icon-wrap {
  width: 108px;
  height: 108px;
  position: relative;
  z-index: 2;
  display: grid;
  place-items: center;
  filter: drop-shadow(0 6px 14px rgba(0, 20, 44, 0.45));
  transition: transform 0.42s cubic-bezier(0.22, 1, 0.36, 1), filter 0.35s ease;
}

.ztg-service-card:hover .ztg-card-icon-wrap {
  transform: translateY(-4px) scale(1.09);
  filter: drop-shadow(0 12px 22px rgba(34, 211, 238, 0.55));
}

.ztg-card-icon-wrap img {
  width: 100%;
  height: 100%;
  object-fit: contain;
}

.ztg-card-fallback {
  font-size: 28px;
  font-weight: 700;
  color: #e0f7ff;
}

.ztg-card-label {
  position: relative;
  z-index: 2;
  font-size: clamp(19px, 1.5vw, 26px);
  font-weight: 700;
  color: #f0fbff;
  letter-spacing: 0.03em;
  text-shadow:
    0 2px 10px rgba(0, 16, 38, 0.75),
    0 1px 3px rgba(0, 14, 34, 0.85);
  transition: color 0.25s ease, transform 0.35s ease;
}

.ztg-service-card:hover .ztg-card-label {
  color: #ffffff;
}

.ztg-card-enter {
  position: relative;
  z-index: 2;
  font-size: 12px;
  font-weight: 500;
  color: rgba(186, 244, 255, 0.9);
  opacity: 0;
  transform: translateY(6px);
  transition: opacity 0.28s ease, transform 0.32s cubic-bezier(0.22, 1, 0.36, 1);
}

.ztg-service-card:hover .ztg-card-enter,
.ztg-service-card.launching .ztg-card-enter {
  opacity: 1;
  transform: translateY(0);
}

/* ---- Liquid-Glass Shortcut Dock ---- */
.ztg-shortcuts {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 0.7rem;
  margin-top: clamp(0.5rem, 1.2vh, 1.2rem);
  padding: 1.05rem 1.7rem;
  border-radius: 20px;
  background: linear-gradient(
    145deg,
    rgba(10, 42, 72, 0.22),
    rgba(6, 28, 52, 0.28)
  );
  backdrop-filter: blur(9px) saturate(145%);
  -webkit-backdrop-filter: blur(9px) saturate(145%);
  border: 1px solid rgba(210, 246, 255, 0.28);
  box-shadow:
    0 10px 28px rgba(0, 12, 30, 0.2),
    inset 0 1px 1px rgba(255, 255, 255, 0.32);
  transition: background 0.32s ease, border-color 0.32s ease, transform 0.35s cubic-bezier(0.22, 1, 0.36, 1);
}

.ztg-shortcuts:hover {
  background: linear-gradient(
    145deg,
    rgba(10, 46, 80, 0.38),
    rgba(6, 30, 56, 0.46)
  );
  border-color: rgba(205, 246, 255, 0.48);
  transform: translateY(-2px);
}

.ztg-shortcut-group {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  justify-content: center;
  gap: 0.55rem;
}

.ztg-shortcut-title {
  font-size: 12.5px;
  font-weight: 600;
  color: #e0f7ff;
  white-space: nowrap;
  padding: 6px 12px;
  background: rgba(24, 78, 118, 0.32);
  border-radius: 10px 0 0 10px;
  border-right: 1px solid rgba(200, 244, 255, 0.36);
  text-shadow: 0 1px 4px rgba(0, 16, 36, 0.6);
}

.ztg-shortcut-items {
  display: flex;
  flex-wrap: wrap;
  justify-content: center;
  gap: 0.5rem;
}

.ztg-shortcut-item {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  padding: 5px 13px 5px 7px;
  border: 1px solid rgba(205, 246, 255, 0.28);
  border-radius: 12px;
  background: rgba(18, 70, 110, 0.3);
  color: #f0fbff;
  font-size: 13px;
  font-weight: 600;
  text-shadow: 0 1px 4px rgba(0, 16, 36, 0.65);
  cursor: pointer;
  transition:
    background 0.22s ease,
    border-color 0.22s ease,
    transform 0.22s cubic-bezier(0.22, 1, 0.36, 1),
    box-shadow 0.22s ease;
}

.ztg-shortcut-item:hover {
  background: rgba(24, 152, 184, 0.68);
  border-color: rgba(186, 244, 255, 0.68);
  color: #ffffff;
  transform: translateY(-2.5px);
  box-shadow: 0 8px 18px rgba(14, 165, 233, 0.32);
}

.ztg-shortcut-item img {
  width: 24px;
  height: 24px;
  border-radius: 7px;
  object-fit: cover;
  flex-shrink: 0;
}

.ztg-vis-toggle {
  position: fixed;
  bottom: 48px;
  right: 22px;
  z-index: 2000;
  width: 40px;
  height: 40px;
  border-radius: 50%;
  background: rgba(22, 74, 112, 0.58);
  backdrop-filter: blur(14px);
  border: 1px solid rgba(183, 238, 255, 0.42);
  color: #b7eeff;
  font-size: 18px;
  cursor: pointer;
  display: flex;
  align-items: center;
  justify-content: center;
  transition: background 0.25s, transform 0.2s;
}

.ztg-vis-toggle:hover {
  background: rgba(35, 163, 188, 0.85);
  transform: scale(1.06);
}

.ztg-vis-toggle.off {
  text-decoration: line-through;
  text-decoration-color: #ff6b6b;
  text-decoration-thickness: 2px;
}

.ztg-footer {
  position: fixed;
  bottom: 10px;
  left: 0;
  width: 100%;
  text-align: center;
  font-size: 13px;
  color: rgba(255, 255, 255, 0.94);
  line-height: 1.45;
  text-shadow: 0 1px 6px rgba(0, 0, 0, 0.68);
  pointer-events: none;
}

@media (max-height: 780px) {
  .ztg-home {
    padding-top: clamp(56px, 9vh, 88px);
  }
  .ztg-services {
    margin-top: clamp(2rem, 5vh, 3.5rem);
  }
}

@media (max-width: 720px) {
  .ztg-user-info-btn {
    display: none;
  }
  .ztg-user-pill {
    padding: 4px 8px 4px 4px;
  }
}
</style>
