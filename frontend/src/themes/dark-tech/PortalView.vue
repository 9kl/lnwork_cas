<script setup lang="ts">
import { computed } from 'vue';
import { Key, Link, Setting, Star, SwitchButton, User } from '@element-plus/icons-vue';
import type { PortalThemeProps } from '../types';
import AsyncError from '../../components/AsyncError.vue';
import ProductBrand from '../../components/ProductBrand.vue';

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
  <div class="dt-portal" :style="imageStyle">
    <video
      v-if="theme.portal_bg_url && theme.portal_bg_type === 'video'"
      class="dt-bg-video"
      :src="theme.portal_bg_url"
      autoplay
      muted
      loop
      playsinline
    />
    <div v-if="theme.portal_bg_url" class="dt-bg-scrim" />

    <header class="dt-header">
      <ProductBrand
        :title="branding.portal_title || '领数云开放平台'"
        subtitle="统一身份认证门户"
      />
      <div class="actions">
        <el-button v-if="user.is_super_admin" type="primary" @click="emit('openAdmin')">
          <el-icon style="margin-right: 4px"><Setting /></el-icon>
          管理控制台
        </el-button>
        <el-button @click="emit('openDefaultSystem')">
          <el-icon style="margin-right: 4px"><Star /></el-icon>
          默认系统
        </el-button>
        <el-button @click="emit('openPassword')">
          <el-icon style="margin-right: 4px"><Key /></el-icon>
          修改密码
        </el-button>
        <el-button @click="emit('logout')">
          <el-icon style="margin-right: 4px"><SwitchButton /></el-icon>
          退出 ({{ user.display_name || user.username }})
        </el-button>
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

      <section class="dt-welcome">
        <h1>欢迎回来，{{ user.display_name || user.username }}</h1>
        <p class="muted">
          <el-icon style="vertical-align: -2px"><User /></el-icon>
          {{ user.username }}
          <span v-if="user.department"> · {{ user.department }}</span>
          <span v-if="user.job_title"> · {{ user.job_title }}</span>
        </p>
      </section>

      <section>
        <h2 class="dt-section-title">已接入业务系统</h2>
        <el-empty
          v-if="!loading && subsystems.length === 0"
          description="暂无已配置的业务系统，请联系管理员在控制台添加接入子系统"
        />
        <div v-else class="dt-grid">
          <article v-for="sub in subsystems" :key="sub.id" class="dt-sub-card">
            <div class="dt-sub-top">
              <div class="dt-avatar">
                <img v-if="sub.icon_url" :src="sub.icon_url" :alt="sub.name" />
                <span v-else>{{ sub.name.slice(0, 2) }}</span>
              </div>
              <div class="dt-sub-info">
                <h3>{{ sub.name }}</h3>
                <code>{{ sub.app_code }}</code>
              </div>
              <el-tag v-if="user.default_subsystem_id === sub.id" type="success" size="small">
                默认
              </el-tag>
            </div>

            <p class="dt-sub-desc">{{ sub.description || '支持 CAS 3.0 统一单点登录认证接入。' }}</p>

            <div v-if="sub.shortcuts.length" class="dt-shortcuts">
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

            <div class="dt-sub-footer">
              <el-button
                type="primary"
                :loading="launchingId === sub.id"
                style="width: 100%"
                @click="emit('launch', sub.id)"
              >
                单点登录进入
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
  background:
    radial-gradient(circle at 12% 0%, rgba(37, 99, 235, 0.16), transparent 36%),
    var(--cas-bg);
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
  background: linear-gradient(180deg, rgba(9, 14, 27, 0.62), rgba(9, 14, 27, 0.78));
}

.dt-header {
  height: 72px;
  padding: 0 28px;
  border-bottom: 1px solid var(--cas-border);
  background: rgba(17, 24, 39, 0.92);
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
}

.dt-main {
  flex: 1;
  width: 100%;
  max-width: 1200px;
  margin: 0 auto;
  padding: 28px 24px 40px;
}

.dt-welcome {
  margin-bottom: 28px;
}

.dt-welcome h1 {
  font-size: 24px;
  margin-bottom: 6px;
}

.dt-section-title {
  font-size: 16px;
  margin-bottom: 16px;
}

.dt-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(300px, 1fr));
  gap: 18px;
}

.dt-sub-card {
  background: rgba(17, 24, 39, 0.92);
  backdrop-filter: blur(8px);
  border: 1px solid var(--cas-border);
  border-radius: 12px;
  padding: 20px;
  display: flex;
  flex-direction: column;
  gap: 14px;
  transition: border-color 0.2s, transform 0.2s;
}

.dt-sub-card:hover {
  border-color: #3b82f6;
  transform: translateY(-2px);
}

.dt-sub-top {
  display: flex;
  align-items: center;
  gap: 12px;
}

.dt-avatar {
  width: 44px;
  height: 44px;
  border-radius: 10px;
  background: linear-gradient(135deg, #1d4ed8, #0284c7);
  display: grid;
  place-items: center;
  color: #fff;
  font-weight: 600;
  overflow: hidden;
  flex-shrink: 0;
}

.dt-avatar img {
  width: 100%;
  height: 100%;
  object-fit: cover;
}

.dt-sub-info {
  min-width: 0;
  flex: 1;
}

.dt-sub-info h3 {
  margin: 0;
  font-size: 16px;
}

.dt-sub-info code {
  font-size: 12px;
  color: var(--cas-muted);
}

.dt-sub-desc {
  margin: 0;
  font-size: 13px;
  color: var(--cas-muted);
  line-height: 1.6;
  min-height: 36px;
}

.dt-shortcuts {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.dt-pill {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  padding: 5px 10px;
  border-radius: 999px;
  border: 1px solid var(--cas-border);
  background: var(--cas-surface-alt);
  color: var(--cas-link);
  font-size: 12px;
  cursor: pointer;
}

.dt-pill:hover {
  border-color: #3b82f6;
  background: #142641;
}

.dt-pill-icon {
  width: 15px;
  height: 15px;
  border-radius: 50%;
  object-fit: cover;
}

.dt-sub-footer {
  margin-top: auto;
}

.dt-footer {
  text-align: center;
  padding: 16px;
  font-size: 12px;
  color: var(--cas-muted);
  border-top: 1px solid var(--cas-border);
}
</style>
