<script setup lang="ts">
import { computed } from 'vue';
import { Lock, Refresh, User } from '@element-plus/icons-vue';
import type { LoginThemeProps } from '../types';
import AsyncError from '../../components/AsyncError.vue';

const props = defineProps<LoginThemeProps>();
const emit = defineEmits<{ submit: []; refreshCaptcha: [] }>();

const imageStyle = computed(() =>
  props.theme.login_bg_url && props.theme.login_bg_type === 'image'
    ? {
        backgroundImage: `url(${props.theme.login_bg_url})`,
        backgroundSize: 'cover',
        backgroundPosition: 'center',
      }
    : {},
);
</script>

<template>
  <div class="le-login-page" :style="imageStyle">
    <video
      v-if="theme.login_bg_url && theme.login_bg_type === 'video'"
      class="le-bg-video"
      :src="theme.login_bg_url"
      autoplay
      muted
      loop
      playsinline
    />
    <div v-if="theme.login_bg_url" class="le-bg-scrim" />

    <header class="le-top-bar">
      <div class="le-brand">
        <span class="le-brand-badge">ID</span>
        <strong>{{ branding.site_title || '领数云统一身份认证' }}</strong>
      </div>
      <span class="le-top-tag">CAS 3.0 统一认证中心</span>
    </header>

    <main class="le-center">
      <section class="le-card">
        <div class="le-card-banner">
          <h1>欢迎登录</h1>
          <p v-if="serviceParam" :title="serviceParam">认证通过后将自动返回目标业务系统</p>
          <p v-else>使用统一账号一站式访问全部业务平台</p>
        </div>

        <div class="le-card-body">
          <AsyncError v-if="error" :message="error" style="margin-bottom: 16px" />

          <el-form label-position="top" @submit.prevent="emit('submit')">
            <el-form-item label="登录账号">
              <el-input
                v-model="form.username"
                size="large"
                placeholder="请输入用户名（不区分大小写）"
                autocomplete="username"
                :prefix-icon="User"
                maxlength="64"
              />
            </el-form-item>

            <el-form-item label="登录密码">
              <el-input
                v-model="form.password"
                type="password"
                size="large"
                show-password
                placeholder="请输入密码或动态临时密码"
                autocomplete="current-password"
                :prefix-icon="Lock"
                maxlength="128"
              />
            </el-form-item>

            <el-form-item v-if="showCaptcha" label="图形验证码">
              <div class="le-captcha-row">
                <el-input
                  v-model="form.captchaCode"
                  size="large"
                  placeholder="输入右侧字符"
                  maxlength="8"
                />
                <button
                  type="button"
                  class="le-captcha-btn"
                  title="点击刷新验证码"
                  @click="emit('refreshCaptcha')"
                >
                  <img v-if="captchaImage" :src="captchaImage" alt="验证码" />
                  <el-icon v-else><Refresh /></el-icon>
                </button>
              </div>
            </el-form-item>

            <div class="le-options">
              <el-checkbox v-model="form.rememberMe">{{ rememberLabel }}</el-checkbox>
              <span v-if="sm2Enabled" class="le-sm2">SM2 国密加密传输</span>
            </div>

            <el-button
              type="primary"
              native-type="submit"
              size="large"
              :loading="loading"
              :disabled="cooldownSeconds > 0"
              style="width: 100%; margin-top: 14px"
            >
              {{ cooldownSeconds > 0 ? `请求过于频繁，请 ${cooldownSeconds} 秒后重试` : '安全登录' }}
            </el-button>
          </el-form>

          <div v-if="branding.login_tips" class="le-tips">
            <strong>温馨提示：</strong>{{ branding.login_tips }}
          </div>
        </div>
      </section>
    </main>

    <footer class="le-footer">
      <span>主办单位：{{ branding.copyright || '成都领数云科技有限公司' }}</span>
      <span v-if="branding.support_text"> · 技术支持：{{ branding.support_text }}</span>
    </footer>
  </div>
</template>

<style scoped>
.le-login-page {
  position: relative;
  min-height: 100dvh;
  display: flex;
  flex-direction: column;
  color-scheme: light;
  color: #0f172a;
  background: linear-gradient(180deg, #eff6ff 0%, #f8fafc 45%, #f1f5f9 100%);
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
  background: rgba(248, 250, 252, 0.72);
  backdrop-filter: blur(4px);
}

.le-top-bar {
  height: 64px;
  padding: 0 32px;
  background: rgba(255, 255, 255, 0.92);
  border-bottom: 1px solid #e2e8f0;
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.le-brand {
  display: flex;
  align-items: center;
  gap: 10px;
  font-size: 17px;
  color: #0f172a;
}

.le-brand-badge {
  width: 32px;
  height: 32px;
  border-radius: 8px;
  background: #2563eb;
  color: #fff;
  font-size: 13px;
  font-weight: 700;
  display: grid;
  place-items: center;
}

.le-top-tag {
  font-size: 12px;
  color: #475569;
  padding: 4px 10px;
  border-radius: 999px;
  background: #eff6ff;
  border: 1px solid #bfdbfe;
}

.le-center {
  flex: 1;
  display: grid;
  place-items: center;
  padding: 28px 16px;
}

.le-card {
  width: 440px;
  max-width: 100%;
  background: #ffffff;
  border: 1px solid #e2e8f0;
  border-radius: 16px;
  overflow: hidden;
  box-shadow: 0 18px 48px rgba(15, 23, 42, 0.08);
}

.le-card-banner {
  padding: 26px 32px 22px;
  background: linear-gradient(135deg, #1d4ed8, #2563eb);
  color: #ffffff;
}

.le-card-banner h1 {
  margin: 0 0 6px;
  font-size: 22px;
}

.le-card-banner p {
  margin: 0;
  font-size: 13px;
  color: rgba(255, 255, 255, 0.88);
}

.le-card-body {
  padding: 28px 32px 26px;
}

.le-card-body :deep(.el-form-item__label) {
  color: #334155 !important;
  font-weight: 500;
}

.le-captcha-row {
  display: flex;
  gap: 10px;
  width: 100%;
}

.le-captcha-btn {
  width: 132px;
  height: 40px;
  padding: 0;
  border: 1px solid #cbd5e1;
  border-radius: 6px;
  overflow: hidden;
  cursor: pointer;
  background: #f8fafc;
}

.le-captcha-btn img {
  width: 100%;
  height: 100%;
  object-fit: cover;
}

.le-options {
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.le-sm2 {
  font-size: 12px;
  color: #059669;
  font-weight: 500;
}

.le-tips {
  margin-top: 18px;
  padding: 12px 14px;
  border-radius: 8px;
  background: #f8fafc;
  border: 1px solid #e2e8f0;
  font-size: 12px;
  color: #475569;
  line-height: 1.65;
}

.le-footer {
  padding: 16px;
  text-align: center;
  font-size: 12px;
  color: #64748b;
}
</style>
