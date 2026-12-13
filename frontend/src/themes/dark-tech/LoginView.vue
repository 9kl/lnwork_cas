<script setup lang="ts">
import { computed } from 'vue';
import { Lock, Refresh, User } from '@element-plus/icons-vue';
import type { LoginThemeProps } from '../types';
import AsyncError from '../../components/AsyncError.vue';
import ProductBrand from '../../components/ProductBrand.vue';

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
  <div class="dt-login-page" :style="imageStyle">
    <video
      v-if="theme.login_bg_url && theme.login_bg_type === 'video'"
      class="dt-bg-video"
      :src="theme.login_bg_url"
      autoplay
      muted
      loop
      playsinline
    />
    <div v-if="theme.login_bg_url" class="dt-bg-scrim" />

    <div class="dt-shell">
      <section class="dt-hero">
        <ProductBrand
          :title="branding.site_title || '领数云统一身份认证'"
          subtitle="CAS 3.0 Single Sign-On"
        />
        <h2 class="dt-headline">一次认证，全网安全通行</h2>
        <p class="dt-desc">
          统一身份目录、标准化 CAS 3.0 票据认证、国密 SM2 凭据加密传输、动态临时密码与全生命周期密码安全治理。
        </p>
        <div class="dt-badges">
          <span class="dt-badge">CAS 3.0 协议</span>
          <span class="dt-badge">国密 SM2 传输</span>
          <span class="dt-badge">单点登出 SLO</span>
          <span class="dt-badge">密码周期治理</span>
        </div>
        <div v-if="branding.login_tips" class="dt-tips">
          <div class="dt-tips-title">安全提示</div>
          <p>{{ branding.login_tips }}</p>
        </div>
      </section>

      <section class="dt-card">
        <div class="dt-card-head">
          <h1>账号登录</h1>
          <p v-if="serviceParam" class="dt-hint" :title="serviceParam">正在为接入系统进行单点认证</p>
          <p v-else class="dt-hint">登录统一门户或管理控制台</p>
        </div>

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
            <div class="dt-captcha-row">
              <el-input
                v-model="form.captchaCode"
                size="large"
                placeholder="输入右侧字符"
                maxlength="8"
              />
              <button
                type="button"
                class="dt-captcha-btn"
                title="点击刷新验证码"
                @click="emit('refreshCaptcha')"
              >
                <img v-if="captchaImage" :src="captchaImage" alt="图形验证码" />
                <el-icon v-else><Refresh /></el-icon>
              </button>
            </div>
          </el-form-item>

          <div class="dt-options">
            <el-checkbox v-model="form.rememberMe">{{ rememberLabel }}</el-checkbox>
            <span v-if="sm2Enabled" class="dt-sm2">SM2 加密保护</span>
          </div>

          <el-button
            type="primary"
            native-type="submit"
            size="large"
            :loading="loading"
            :disabled="cooldownSeconds > 0"
            style="width: 100%; margin-top: 12px"
          >
            {{ cooldownSeconds > 0 ? `请求过于频繁，请 ${cooldownSeconds} 秒后重试` : '立即登录' }}
          </el-button>
        </el-form>
      </section>
    </div>

    <footer class="dt-footer">
      <span>主办单位：{{ branding.copyright || '成都领数云科技有限公司' }}</span>
      <span v-if="branding.support_text"> · 技术支持：{{ branding.support_text }}</span>
    </footer>
  </div>
</template>

<style scoped>
.dt-login-page {
  position: relative;
  min-height: 100dvh;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  padding: 28px 24px 20px;
  background:
    radial-gradient(circle at 18% 20%, rgba(37, 99, 235, 0.22), transparent 42%),
    radial-gradient(circle at 82% 80%, rgba(14, 165, 233, 0.16), transparent 40%),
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
  background: linear-gradient(135deg, rgba(9, 14, 27, 0.62), rgba(11, 16, 32, 0.78));
}

.dt-shell {
  margin: auto;
  width: 100%;
  max-width: 960px;
  display: grid;
  grid-template-columns: 1.1fr 0.9fr;
  gap: 32px;
  align-items: center;
}

.dt-headline {
  font-size: 30px;
  line-height: 1.3;
  margin: 28px 0 14px;
  color: #f8fafc;
}

.dt-desc {
  color: var(--cas-muted);
  line-height: 1.7;
  margin: 0 0 20px;
}

.dt-badges {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-bottom: 24px;
}

.dt-badge {
  font-size: 12px;
  padding: 4px 10px;
  border-radius: 999px;
  background: rgba(37, 99, 235, 0.16);
  border: 1px solid rgba(59, 130, 246, 0.35);
  color: var(--cas-link);
}

.dt-tips {
  background: rgba(17, 24, 39, 0.74);
  border: 1px solid var(--cas-border);
  border-radius: 10px;
  padding: 14px 16px;
}

.dt-tips-title {
  font-size: 12px;
  font-weight: 600;
  color: var(--cas-warning);
  margin-bottom: 6px;
}

.dt-tips p {
  margin: 0;
  font-size: 13px;
  color: var(--cas-muted);
  line-height: 1.6;
}

.dt-card {
  background: rgba(17, 24, 39, 0.94);
  backdrop-filter: blur(10px);
  border: 1px solid var(--cas-border);
  border-radius: 12px;
  padding: 32px;
  box-shadow: 0 20px 50px rgba(0, 0, 0, 0.45);
}

.dt-card-head {
  margin-bottom: 22px;
}

.dt-card-head h1 {
  font-size: 22px;
  margin-bottom: 6px;
}

.dt-hint {
  margin: 0;
  font-size: 13px;
  color: var(--cas-muted);
}

.dt-captcha-row {
  display: flex;
  gap: 10px;
  width: 100%;
}

.dt-captcha-btn {
  flex: none;
  width: 136px;
  height: 40px;
  padding: 0;
  border-radius: 6px;
  border: 1px solid var(--cas-border);
  background: var(--cas-surface-alt);
  cursor: pointer;
  overflow: hidden;
  display: grid;
  place-items: center;
}

.dt-captcha-btn img {
  width: 100%;
  height: 100%;
  object-fit: cover;
}

.dt-options {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-top: 4px;
}

.dt-sm2 {
  font-size: 12px;
  color: var(--cas-success);
}

.dt-footer {
  text-align: center;
  font-size: 12px;
  color: var(--cas-muted);
  padding-top: 20px;
}

@media (max-width: 820px) {
  .dt-shell {
    grid-template-columns: 1fr;
    max-width: 440px;
  }
  .dt-hero {
    display: none;
  }
}
</style>
