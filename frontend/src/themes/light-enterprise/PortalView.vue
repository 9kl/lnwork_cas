<script setup lang="ts">
import { computed } from 'vue';
import { Key, Link, Setting, Star, SwitchButton } from '@element-plus/icons-vue';
import type { PortalThemeProps } from '../types';
import AsyncError from '../../components/AsyncError.vue';

const props = defineProps<PortalThemeProps>();
const emit = defineEmits<{
  launch: [subsystemId: string, shortcutId?: string];
  openAdmin: [];
  openProfile: [];
  openDefaultSystem: [];
  openPassword: [];
  logout: [];
}>();

const imageStyle = computed(() =>
  props.theme.portal_bg_url && props.theme.portal_bg_type === 'image'
    ? {
        backgroundImage: `url(${props.theme.portal_bg_url})`,
        backgroundSize: 'cover',
        backgroundPosition: 'center',
        backgroundAttachment: 'fixed',
      }
    : {},
);
</script>

<template>
  <div class="le-portal" :style="imageStyle">
    <video
      v-if="theme.portal_bg_url && theme.portal_bg_type === 'video'"
      class="le-bg-video"
      :src="theme.portal_bg_url"
      autoplay
      muted
      loop
      playsinline
    />
    <div v-if="theme.portal_bg_url" class="le-bg-scrim" />

    <header class="le-header">
      <div class="le-brand">
        <span class="le-brand-badge">ID</span>
        <div>
          <strong>{{ branding.portal_title || '领数云开放平台' }}</strong>
          <small>统一身份认证门户</small>
        </div>
      </div>
      <div class="actions">
        <el-button v-if="user.is_super_admin" type="primary" @click="emit('openAdmin')">
          <el-icon style="margin-right: 4px"><Setting /></el-icon>
          管理控制台
        </el-button>
        <el-button plain @click="emit('logout')">
          <el-icon style="margin-right: 4px"><SwitchButton /></el-icon>
          退出登录
        </el-button>
      </div>
    </header>

    <div class="le-workspace" v-loading="loading">
      <!-- Distinct Left Profile & Quick Settings Rail -->
      <aside class="le-profile-rail">
        <div class="le-profile-card">
          <div class="le-avatar-circle">{{ (user.display_name || user.username).slice(0, 1).toUpperCase() }}</div>
          <h2>{{ user.display_name || user.username }}</h2>
          <code class="le-user-code">{{ user.username }}</code>
          <p v-if="user.department" class="le-dept">{{ user.department }}</p>

          <div class="le-rail-actions">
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
          <h1>应用工作台</h1>
          <span>共 {{ subsystems.length }} 个已接入业务系统</span>
        </div>

        <el-empty v-if="!loading && subsystems.length === 0" description="暂无可用业务系统" />

        <div v-else class="le-app-list">
          <article v-for="sub in subsystems" :key="sub.id" class="le-app-card">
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
                :loading="launchingId === sub.id"
                @click="emit('launch', sub.id)"
              >
                进入系统
              </el-button>
            </div>

            <div v-if="sub.shortcuts.length" class="le-shortcut-bar">
              <span class="le-sc-label">快捷直达：</span>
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
  background: #f1f5f9;
  isolation: isolate;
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
  background: rgba(241, 245, 249, 0.78);
  backdrop-filter: blur(4px);
}

.le-header {
  height: 68px;
  padding: 0 28px;
  background: rgba(255, 255, 255, 0.96);
  border-bottom: 1px solid #e2e8f0;
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.le-brand {
  display: flex;
  align-items: center;
  gap: 12px;
}

.le-brand-badge {
  width: 36px;
  height: 36px;
  border-radius: 9px;
  background: #2563eb;
  color: #ffffff;
  font-weight: 700;
  display: grid;
  place-items: center;
}

.le-brand strong {
  display: block;
  font-size: 16px;
  color: #0f172a;
}

.le-brand small {
  color: #64748b;
  font-size: 12px;
}

.le-workspace {
  flex: 1;
  width: 100%;
  max-width: 1240px;
  margin: 0 auto;
  padding: 28px 24px 40px;
  display: grid;
  grid-template-columns: 280px minmax(0, 1fr);
  gap: 24px;
  align-items: start;
}

.le-profile-card {
  background: #ffffff;
  border: 1px solid #e2e8f0;
  border-radius: 14px;
  padding: 24px 20px;
  text-align: center;
  box-shadow: 0 4px 14px rgba(15, 23, 42, 0.04);
}

.le-avatar-circle {
  width: 64px;
  height: 64px;
  margin: 0 auto 12px;
  border-radius: 50%;
  background: linear-gradient(135deg, #2563eb, #0ea5e9);
  color: #ffffff;
  font-size: 24px;
  font-weight: 700;
  display: grid;
  place-items: center;
}

.le-profile-card h2 {
  margin: 0 0 4px;
  font-size: 18px;
  color: #0f172a;
}

.le-user-code {
  font-size: 12px;
  color: #64748b;
}

.le-dept {
  margin: 6px 0 0;
  font-size: 13px;
  color: #475569;
}

.le-rail-actions {
  margin-top: 20px;
  padding-top: 16px;
  border-top: 1px solid #e2e8f0;
  display: grid;
  gap: 8px;
}

.le-rail-btn {
  width: 100%;
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 10px 12px;
  border-radius: 8px;
  border: 1px solid #e2e8f0;
  background: #f8fafc;
  color: #334155;
  font-size: 13px;
  cursor: pointer;
  transition: background 0.15s, border-color 0.15s;
}

.le-rail-btn:hover {
  background: #eff6ff;
  border-color: #93c5fd;
  color: #1d4ed8;
}

.le-section-head {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  margin-bottom: 16px;
}

.le-section-head h1 {
  margin: 0;
  font-size: 20px;
  color: #0f172a;
}

.le-section-head span {
  font-size: 13px;
  color: #64748b;
}

.le-app-list {
  display: grid;
  gap: 14px;
}

.le-app-card {
  background: #ffffff;
  border: 1px solid #e2e8f0;
  border-radius: 12px;
  padding: 18px 20px;
  box-shadow: 0 2px 10px rgba(15, 23, 42, 0.04);
}

.le-app-row {
  display: flex;
  align-items: center;
  gap: 16px;
}

.le-app-icon {
  width: 48px;
  height: 48px;
  border-radius: 12px;
  background: linear-gradient(135deg, #1d4ed8, #0284c7);
  color: #ffffff;
  font-weight: 700;
  padding: 6px;
  display: grid;
  place-items: center;
  overflow: hidden;
  flex-shrink: 0;
  box-shadow: 0 4px 10px rgba(2, 132, 199, 0.22);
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
  font-size: 16px;
  color: #0f172a;
}

.le-app-meta p {
  margin: 4px 0 0;
  font-size: 13px;
  color: #64748b;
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
  gap: 5px;
  padding: 5px 10px;
  border-radius: 999px;
  border: 1px solid #dbeafe;
  background: #eff6ff;
  color: #1d4ed8;
  font-size: 12px;
  cursor: pointer;
}

.le-sc-chip:hover {
  background: #dbeafe;
}

.le-sc-chip img {
  width: 15px;
  height: 15px;
  border-radius: 50%;
  object-fit: cover;
}

.le-footer {
  padding: 16px;
  text-align: center;
  font-size: 12px;
  color: #64748b;
  border-top: 1px solid #e2e8f0;
  background: rgba(255, 255, 255, 0.8);
}

@media (max-width: 860px) {
  .le-workspace {
    grid-template-columns: 1fr;
  }
}
</style>
