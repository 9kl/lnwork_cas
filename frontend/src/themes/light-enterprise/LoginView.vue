<script setup lang="ts">
import { computed, ref, watch } from 'vue';
import { Lock, Refresh, User } from '@element-plus/icons-vue';
import type { LoginThemeProps } from '../types';
import AsyncError from '../../components/AsyncError.vue';
import defaultLoginBg from './assets/login-bg.jpg';
import loginHeroImg from './assets/login-hero.jpg';

const props = defineProps<LoginThemeProps>();
const emit = defineEmits<{ submit: []; refreshCaptcha: [] }>();

const errorShake = ref(false);

watch(
  () => props.error,
  (val) => {
    if (!val) return;
    errorShake.value = false;
    requestAnimationFrame(() => {
      errorShake.value = true;
      window.setTimeout(() => {
        errorShake.value = false;
      }, 460);
    });
  },
);

const isVideo = computed(
  () => props.theme.login_bg_type === 'video' && Boolean(props.theme.login_bg_url),
);

const effectiveBgUrl = computed(() => props.theme.login_bg_url || defaultLoginBg);

const imageStyle = computed(() =>
  !isVideo.value
    ? {
        backgroundImage: `url(${effectiveBgUrl.value})`,
        backgroundSize: 'cover',
        backgroundPosition: 'center',
      }
    : {},
);

const tipText = computed(
  () =>
    (props.branding.login_tips || '').trim() ||
    '用户名不区分大小写；首次登录或密码过期须立即更新密码，忘记密码请联系管理员重置。',
);
</script>

<template>
  <div class="le-login-page" :style="imageStyle">
    <video
      v-if="isVideo"
      class="le-bg-video"
      :src="effectiveBgUrl"
      autoplay
      muted
      loop
      playsinline
    />
    <div v-if="theme.login_bg_url" class="le-bg-scrim" />

    <header class="le-top-bar">
      <div class="le-brand">
        <div class="le-brand-logo">
          <img src="/apple-touch-icon.png" alt="Logo" />
        </div>
        <strong>{{ branding.site_title || '领数云统一身份认证' }}</strong>
      </div>
      <span class="le-top-tag">CAS 3.0 统一身份认证中心</span>
    </header>

    <main class="le-center">
      <section class="le-split-card" :class="{ shake: errorShake }">
        <!-- Left 3D Enterprise Showcase Pane -->
        <div class="le-showcase-pane">
          <div class="le-showcase-badge">政企级安全认证</div>
          <h2>一次认证，安全协同</h2>
          <p>统一账号体系、标准化单点登录与全生命周期密码治理，助力政企数字化高效办公。</p>

          <div class="le-hero-art-wrap">
            <img :src="loginHeroImg" alt="统一身份认证安全盾" class="le-hero-art" />
          </div>

          <div class="le-pillars">
            <span>CAS 3.0 单点登录</span>
            <span>国密 SM2 加密</span>
            <span>动态临时密码</span>
          </div>
        </div>

        <!-- Right Pure-White Login Form Pane -->
        <div class="le-form-pane">
          <div class="le-form-head">
            <h1>欢迎登录</h1>
            <p v-if="serviceParam" :title="serviceParam">认证通过后将自动返回目标业务系统</p>
            <p v-else>使用统一账号一站式访问全部业务平台</p>
          </div>

          <AsyncError v-if="error" :message="error" style="margin-bottom: 16px" />

          <el-form label-position="top" @submit.prevent="emit('submit')">
            <el-form-item label="登录账号">
              <el-input
                v-model="form.username"
                size="large"
                clearable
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
                  tabindex="-1"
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
              <span v-if="sm2Enabled" class="le-sm2">
                <span class="le-sm2-dot" />
                SM2 国密加密
              </span>
            </div>

            <el-button
              type="primary"
              native-type="submit"
              size="large"
              class="le-submit-btn"
              :loading="loading"
              :disabled="cooldownSeconds > 0"
            >
              {{ cooldownSeconds > 0 ? `请求过于频繁，请 ${cooldownSeconds} 秒后重试` : '安全登录' }}
            </el-button>
          </el-form>

          <div class="le-tips">
            <strong>温馨提示：</strong>{{ tipText }}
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
  background-color: #f1f6fc;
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
  background: rgba(248, 250, 252, 0.56);
  backdrop-filter: blur(4px);
}

.le-top-bar {
  height: 66px;
  padding: 0 36px;
  background: rgba(255, 255, 255, 0.82);
  backdrop-filter: blur(14px);
  border-bottom: 1px solid rgba(203, 213, 225, 0.6);
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.le-brand {
  display: flex;
  align-items: center;
  gap: 11px;
  font-size: 17px;
  color: #0f172a;
}

.le-brand-logo {
  width: 36px;
  height: 36px;
  border-radius: 10px;
  padding: 4px;
  background: #ffffff;
  border: 1px solid #e2e8f0;
  box-shadow: 0 2px 8px rgba(37, 99, 235, 0.1);
  display: grid;
  place-items: center;
}

.le-brand-logo img {
  width: 100%;
  height: 100%;
  object-fit: contain;
}

.le-top-tag {
  font-size: 12px;
  font-weight: 500;
  color: #1d4ed8;
  padding: 4px 12px;
  border-radius: 999px;
  background: #eff6ff;
  border: 1px solid #bfdbfe;
}

.le-center {
  flex: 1;
  display: grid;
  place-items: center;
  padding: 28px 20px;
}

.le-split-card {
  width: 100%;
  max-width: 920px;
  display: grid;
  grid-template-columns: 1.02fr 0.98fr;
  background: rgba(255, 255, 255, 0.94);
  backdrop-filter: blur(18px);
  border: 1px solid rgba(203, 213, 225, 0.72);
  border-radius: 22px;
  overflow: hidden;
  box-shadow:
    0 24px 64px rgba(15, 23, 42, 0.09),
    0 4px 16px rgba(37, 99, 235, 0.05);
  animation: le-enter 0.52s cubic-bezier(0.22, 1, 0.36, 1) both;
}

.le-split-card.shake {
  animation: le-shake 0.42s cubic-bezier(0.36, 0.07, 0.19, 0.97) both;
}

@keyframes le-enter {
  from {
    opacity: 0;
    transform: translateY(16px) scale(0.985);
  }
  to {
    opacity: 1;
    transform: translateY(0) scale(1);
  }
}

@keyframes le-shake {
  10%,
  90% {
    transform: translateX(-2px);
  }
  20%,
  80% {
    transform: translateX(4px);
  }
  30%,
  50%,
  70% {
    transform: translateX(-5px);
  }
  40%,
  60% {
    transform: translateX(5px);
  }
}

/* Left Showcase Pane */
.le-showcase-pane {
  padding: 36px 34px 30px;
  background: linear-gradient(155deg, #eff6ff 0%, #dbeafe 55%, #e0f2fe 100%);
  border-right: 1px solid rgba(191, 219, 254, 0.7);
  display: flex;
  flex-direction: column;
}

.le-showcase-badge {
  align-self: flex-start;
  font-size: 11.5px;
  font-weight: 600;
  color: #1d4ed8;
  background: rgba(255, 255, 255, 0.85);
  border: 1px solid #bfdbfe;
  padding: 3px 11px;
  border-radius: 999px;
  margin-bottom: 14px;
}

.le-showcase-pane h2 {
  margin: 0 0 8px;
  font-size: 24px;
  font-weight: 700;
  color: #0f172a;
}

.le-showcase-pane p {
  margin: 0;
  font-size: 13.5px;
  line-height: 1.65;
  color: #475569;
}

.le-hero-art-wrap {
  margin: 22px 0;
  border-radius: 16px;
  overflow: hidden;
  border: 1px solid rgba(255, 255, 255, 0.85);
  box-shadow: 0 12px 28px rgba(37, 99, 235, 0.12);
}

.le-hero-art {
  width: 100%;
  height: 230px;
  object-fit: cover;
  display: block;
}

.le-pillars {
  margin-top: auto;
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.le-pillars span {
  font-size: 12px;
  font-weight: 500;
  color: #1e40af;
  padding: 4px 10px;
  border-radius: 8px;
  background: rgba(255, 255, 255, 0.78);
  border: 1px solid rgba(191, 219, 254, 0.85);
}

/* Right Login Form Pane */
.le-form-pane {
  padding: 38px 38px 32px;
  background: #ffffff;
  display: flex;
  flex-direction: column;
  justify-content: center;
}

.le-form-head {
  margin-bottom: 24px;
}

.le-form-head h1 {
  margin: 0 0 6px;
  font-size: 24px;
  color: #0f172a;
}

.le-form-head p {
  margin: 0;
  font-size: 13.5px;
  color: #64748b;
}

.le-form-pane :deep(.el-form-item__label) {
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
  border-radius: 8px;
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
  margin-top: 2px;
}

.le-sm2 {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-size: 12px;
  color: #047857;
  font-weight: 600;
  padding: 2px 9px;
  border-radius: 999px;
  background: #ecfdf5;
  border: 1px solid #a7f3d0;
}

.le-sm2-dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: #10b981;
}

.le-submit-btn {
  width: 100%;
  margin-top: 16px;
  height: 44px;
  font-size: 15px;
  font-weight: 600;
  border: none;
  background: linear-gradient(135deg, #2563eb 0%, #1d4ed8 100%);
  box-shadow: 0 8px 20px rgba(37, 99, 235, 0.24);
  transition: transform 0.2s ease, box-shadow 0.2s ease;
}

.le-submit-btn:hover:not(:disabled) {
  transform: translateY(-1px);
  box-shadow: 0 12px 26px rgba(37, 99, 235, 0.32);
}

.le-tips {
  margin-top: 20px;
  padding: 12px 14px;
  border-radius: 10px;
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

@media (max-width: 820px) {
  .le-split-card {
    grid-template-columns: 1fr;
    max-width: 440px;
  }
  .le-showcase-pane {
    display: none;
  }
  .le-form-pane {
    padding: 28px 24px;
  }
  .le-top-tag {
    display: none;
  }
}
</style>
