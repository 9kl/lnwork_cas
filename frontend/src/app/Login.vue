<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, reactive, ref } from 'vue';
import { useRoute, useRouter } from 'vue-router';
import { ElMessage } from 'element-plus';
import { apiRequest, ApiError } from '../api/client';
import type { AuthUser, PublicConfig, ThemePublicConfig } from '../api/types';
import { useAuthStore } from '../stores/auth';
import { encryptField } from '../utils/sm2';
import { resolveThemeModule } from '../themes/registry';

interface LoginResponse {
  requires_password_change: boolean;
  reason?: 'first_login' | 'temp_password' | 'password_expired' | '';
  password_change_token?: string;
  redirect_url?: string;
  user: AuthUser;
  service?: string;
}

const route = useRoute();
const router = useRouter();
const auth = useAuthStore();

const config = ref<PublicConfig | null>(auth.publicConfig);
const configResolved = ref(Boolean(auth.publicConfig?.theme?.active_theme));
const loading = ref(false);
const error = ref('');
const showCaptcha = ref(false);
const captchaId = ref('');
const captchaImage = ref('');
const cooldownSeconds = ref(0);
let cooldownTimer: number | null = null;

const form = reactive({
  username: '',
  password: '',
  captchaCode: '',
  rememberMe: false,
});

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

const branding = computed(() => config.value?.branding || defaultBranding);
const themeConfig = computed(() => config.value?.theme || defaultTheme);
const themeModule = computed(() => resolveThemeModule(themeConfig.value.active_theme));

const serviceParam = computed(() => String(route.query.service || ''));
const renewParam = computed(() => String(route.query.renew || '').toLowerCase() === 'true');
const redirectParam = computed(() => String(route.query.redirect || ''));

const rememberLabel = computed(() => {
  const ttl = config.value?.cas?.sso_remember_ttl;
  if (!ttl) return '7 天内保持登录';
  if (ttl >= 86400 && ttl % 86400 === 0) return `${ttl / 86400} 天内保持登录`;
  if (ttl >= 3600 && ttl % 3600 === 0) return `${ttl / 3600} 小时内保持登录`;
  return `${Math.max(1, Math.round(ttl / 60))} 分钟内保持登录`;
});

function startCooldown(seconds: number) {
  const sec = Math.max(1, Math.min(Math.ceil(seconds), 900));
  cooldownSeconds.value = sec;
  if (cooldownTimer !== null) window.clearInterval(cooldownTimer);
  cooldownTimer = window.setInterval(() => {
    if (cooldownSeconds.value <= 1) {
      cooldownSeconds.value = 0;
      if (cooldownTimer !== null) {
        window.clearInterval(cooldownTimer);
        cooldownTimer = null;
      }
    } else {
      cooldownSeconds.value -= 1;
    }
  }, 1000);
}

onBeforeUnmount(() => {
  if (cooldownTimer !== null) {
    window.clearInterval(cooldownTimer);
    cooldownTimer = null;
  }
});

async function refreshCaptcha() {
  try {
    const res = await apiRequest<{ captcha_id: string; image: string }>('/api/public/captcha', {
      suppressUnauthorizedEvent: true,
    });
    captchaId.value = res.captcha_id;
    captchaImage.value = res.image;
    form.captchaCode = '';
  } catch (err) {
    if (err instanceof ApiError && err.status === 429) {
      error.value = err.message;
      const retry = Number(err.data?.retry_after || 0);
      if (retry > 0) startCooldown(retry);
    } else {
      error.value = '加载图形验证码失败，请稍后重试';
    }
  }
}

async function submit() {
  if (cooldownSeconds.value > 0) return;
  error.value = '';
  if (!form.username.trim() || !form.password) {
    error.value = '请输入登录账号和密码';
    return;
  }
  if (showCaptcha.value && !form.captchaCode.trim()) {
    error.value = '请输入图形验证码';
    return;
  }

  loading.value = true;
  try {
    const cfg = config.value || (await auth.loadPublicConfig());
    const encUser = encryptField(form.username.trim(), cfg.sm2);
    const encPwd = encryptField(form.password, cfg.sm2);

    const res = await apiRequest<LoginResponse>('/api/auth/login', {
      method: 'POST',
      suppressUnauthorizedEvent: true,
      body: {
        username: encUser.value,
        password: encPwd.value,
        encrypted: encUser.encrypted,
        captcha_id: showCaptcha.value ? captchaId.value : '',
        captcha_code: showCaptcha.value ? form.captchaCode.trim() : '',
        remember_me: form.rememberMe,
        service: serviceParam.value,
        renew: renewParam.value,
      },
    });

    if (res.requires_password_change && res.password_change_token) {
      auth.setPendingPasswordChange({
        token: res.password_change_token,
        reason: res.reason || 'first_login',
        username: res.user.username,
        displayName: res.user.display_name,
        service: serviceParam.value,
      });
      await router.replace('/force-change-password');
      return;
    }

    auth.setUser(res.user);
    if (res.redirect_url) {
      window.location.href = res.redirect_url;
      return;
    }
    if (redirectParam.value && redirectParam.value.startsWith('/')) {
      await router.replace(redirectParam.value);
      return;
    }
    await router.replace('/portal');
  } catch (err) {
    if (err instanceof ApiError) {
      error.value = err.message;
      if (err.status === 429) {
        startCooldown(Number(err.data?.retry_after || 60));
      } else if (err.data?.captcha_required) {
        showCaptcha.value = true;
        await refreshCaptcha();
      }
    } else {
      error.value = '登录请求失败，请检查网络连接';
    }
  } finally {
    loading.value = false;
  }
}

onMounted(async () => {
  try {
    config.value = await auth.loadPublicConfig(true);
  } catch {
    // fallback defaults
  } finally {
    configResolved.value = true;
  }

  if (route.query.error === 'service_unauthorized') {
    error.value = '目标业务系统未在统一身份认证白名单中，或授权已到期，请联系管理员配置。';
  } else if (route.query.logged_out === '1') {
    ElMessage.info('您已安全退出统一身份认证');
  } else if (route.query.password_changed === '1') {
    ElMessage.success('密码已更新，请使用新密码登录');
  }
});
</script>

<template>
  <component
    v-if="configResolved"
    :is="themeModule.LoginView"
    :branding="branding"
    :theme="themeConfig"
    :form="form"
    :error="error"
    :loading="loading"
    :show-captcha="showCaptcha"
    :captcha-image="captchaImage"
    :cooldown-seconds="cooldownSeconds"
    :remember-label="rememberLabel"
    :sm2-enabled="Boolean(config?.sm2.enabled)"
    :service-param="serviceParam"
    @submit="submit"
    @refresh-captcha="refreshCaptcha"
  />
  <div v-else class="cas-theme-boot" />
</template>

<style scoped>
.cas-theme-boot {
  min-height: 100dvh;
  background: #061830;
}
</style>
