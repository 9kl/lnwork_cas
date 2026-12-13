<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue';
import { ElMessage } from 'element-plus';
import { apiRequest, ApiError } from '../../api/client';
import type { ThemeMeta } from '../../api/types';
import { useAuthStore } from '../../stores/auth';
import AssetPicker from '../../components/AssetPicker.vue';
import AsyncError from '../../components/AsyncError.vue';
import PageHeader from '../../components/PageHeader.vue';

interface SettingsPayload {
  security: {
    password_min_length: number;
    password_max_length: number;
    password_max_age_days: number;
    password_warn_days: number;
    password_history_count: number;
    temp_password_length: number;
    temp_password_ttl_hours: number;
    captcha_threshold: number;
    lockout_threshold: number;
    lockout_duration_minutes: number;
    rate_limit_login_per_minute: number;
    rate_limit_captcha_per_minute: number;
    rate_limit_change_password_per_minute: number;
    rate_limit_authorized_per_minute: number;
  };
  branding: {
    site_title: string;
    portal_title: string;
    copyright: string;
    support_text: string;
    login_tips: string;
    logo_url: string;
    login_bg_url: string;
  };
  theme: {
    active_theme: 'dark-tech' | 'zitonggou' | 'light-enterprise';
    backgrounds: Record<string, { login_bg: string; portal_bg: string }>;
    available_themes: ThemeMeta[];
  };
  assets: {
    dir: string;
    url_prefix: string;
  };
  cas: {
    sso_session_ttl: number;
    sso_remember_ttl: number;
    service_ticket_ttl: number;
    password_change_token_ttl: number;
    sm2_enabled: boolean;
  };
}

const auth = useAuthStore();
const loading = ref(false);
const saving = ref(false);
const error = ref('');

const security = reactive({
  password_min_length: 8,
  password_max_length: 64,
  password_max_age_days: 90,
  password_warn_days: 14,
  password_history_count: 5,
  temp_password_length: 12,
  temp_password_ttl_hours: 24,
  captcha_threshold: 3,
  lockout_threshold: 5,
  lockout_duration_minutes: 30,
  rate_limit_login_per_minute: 10,
  rate_limit_captcha_per_minute: 20,
  rate_limit_change_password_per_minute: 10,
  rate_limit_authorized_per_minute: 60,
});

const branding = reactive({
  site_title: '',
  portal_title: '',
  copyright: '',
  support_text: '',
  login_tips: '',
  logo_url: '',
  login_bg_url: '',
});

const casForm = reactive({
  sso_session_minutes: 1440,
  sso_remember_days: 7,
  service_ticket_ttl: 120,
  password_change_minutes: 15,
  sm2_enabled: true,
});

const activeTheme = ref<'dark-tech' | 'zitonggou' | 'light-enterprise'>('dark-tech');
const availableThemes = ref<ThemeMeta[]>([]);
const themeBackgrounds = reactive<Record<string, { login_bg: string; portal_bg: string }>>({
  'dark-tech': { login_bg: '', portal_bg: '' },
  zitonggou: { login_bg: '', portal_bg: '' },
  'light-enterprise': { login_bg: '', portal_bg: '' },
});
const assetsMeta = reactive({ dir: '', url_prefix: '/assets' });

const currentThemeBg = computed(() => {
  if (!themeBackgrounds[activeTheme.value]) {
    themeBackgrounds[activeTheme.value] = { login_bg: '', portal_bg: '' };
  }
  return themeBackgrounds[activeTheme.value];
});

const activeThemeInfo = computed(
  () => availableThemes.value.find((t) => t.id === activeTheme.value) || null,
);

function formatMinutesHint(minutes: number): string {
  if (minutes >= 1440 && minutes % 1440 === 0) return `= ${minutes / 1440} 天（${minutes * 60} 秒）`;
  if (minutes >= 60 && minutes % 60 === 0) return `= ${minutes / 60} 小时（${minutes * 60} 秒）`;
  return `= ${minutes * 60} 秒`;
}

async function load() {
  loading.value = true;
  error.value = '';
  try {
    const res = await apiRequest<SettingsPayload>('/api/admin/settings');
    Object.assign(security, res.security);
    Object.assign(branding, res.branding);
    if (res.theme) {
      activeTheme.value = res.theme.active_theme;
      availableThemes.value = res.theme.available_themes || [];
      for (const [tid, bgs] of Object.entries(res.theme.backgrounds || {})) {
        themeBackgrounds[tid] = { login_bg: bgs.login_bg || '', portal_bg: bgs.portal_bg || '' };
      }
    }
    if (res.assets) {
      assetsMeta.dir = res.assets.dir;
      assetsMeta.url_prefix = res.assets.url_prefix;
    }
    casForm.sso_session_minutes = Math.max(5, Math.round(res.cas.sso_session_ttl / 60));
    casForm.sso_remember_days = Math.max(1, Math.round(res.cas.sso_remember_ttl / 86400));
    casForm.service_ticket_ttl = res.cas.service_ticket_ttl;
    casForm.password_change_minutes = Math.max(5, Math.round(res.cas.password_change_token_ttl / 60));
    casForm.sm2_enabled = res.cas.sm2_enabled;
  } catch (err) {
    error.value = err instanceof ApiError ? err.message : '加载配置失败';
  } finally {
    loading.value = false;
  }
}

async function save() {
  saving.value = true;
  error.value = '';
  try {
    await apiRequest('/api/admin/settings', {
      method: 'PUT',
      body: {
        security: { ...security },
        branding: { ...branding },
        theme: {
          active_theme: activeTheme.value,
          backgrounds: JSON.parse(JSON.stringify(themeBackgrounds)),
        },
        cas: {
          sso_session_ttl: casForm.sso_session_minutes * 60,
          sso_remember_ttl: casForm.sso_remember_days * 86400,
          service_ticket_ttl: casForm.service_ticket_ttl,
          password_change_token_ttl: casForm.password_change_minutes * 60,
        },
      },
    });
    await auth.loadPublicConfig(true);
    ElMessage.success('安全策略、会话有效期与品牌配置已保存并立即生效');
  } catch (err) {
    error.value = err instanceof ApiError ? err.message : '保存配置失败';
  } finally {
    saving.value = false;
  }
}

onMounted(load);
</script>

<template>
  <PageHeader
    title="安全策略与品牌配置"
    description="集中配置密码有效期、动态临时密码有效期、历史密码防复用、防爆破锁定及门户品牌展示"
  >
    <el-button :loading="loading" @click="load">重置</el-button>
    <el-button type="primary" :loading="saving" @click="save">保存配置</el-button>
  </PageHeader>

  <AsyncError v-if="error" :message="error" style="margin-bottom: 16px" />

  <div class="panel" v-loading="loading">
    <h2>密码生命周期与动态密码策略</h2>
    <el-form label-position="top" class="form-grid">
      <el-form-item label="密码有效期（天，0 表示永不过期）">
        <el-input-number v-model="security.password_max_age_days" :min="0" :max="3650" />
        <small>超过有效期的用户下次登录将被强制要求更新密码。</small>
      </el-form-item>
      <el-form-item label="密码临期提醒（提前天数）">
        <el-input-number v-model="security.password_warn_days" :min="0" :max="365" />
        <small>在到期前指定天数内，统一门户顶部展示改密提醒横幅。</small>
      </el-form-item>
      <el-form-item label="动态临时密码默认有效期（小时）">
        <el-input-number v-model="security.temp_password_ttl_hours" :min="1" :max="168" />
        <small>管理员新建用户或重置密码时生成的动态临时密码有效时长。</small>
      </el-form-item>
      <el-form-item label="动态临时密码长度（位）">
        <el-input-number v-model="security.temp_password_length" :min="10" :max="24" />
      </el-form-item>
      <el-form-item label="密码最短长度（位）">
        <el-input-number v-model="security.password_min_length" :min="8" :max="64" />
      </el-form-item>
      <el-form-item label="历史密码不可重复次数">
        <el-input-number v-model="security.password_history_count" :min="0" :max="20" />
        <small>修改密码时禁止复用最近 N 次已使用过的密码。</small>
      </el-form-item>
    </el-form>
  </div>

  <div class="panel">
    <h2>登录防爆破、锁定与接口限流策略</h2>
    <el-form label-position="top" class="form-grid">
      <el-form-item label="连续失败触发图形验证码次数">
        <el-input-number v-model="security.captcha_threshold" :min="1" :max="20" />
      </el-form-item>
      <el-form-item label="连续失败锁定账号次数">
        <el-input-number v-model="security.lockout_threshold" :min="1" :max="20" />
      </el-form-item>
      <el-form-item label="账号自动锁定时长（分钟）">
        <el-input-number v-model="security.lockout_duration_minutes" :min="1" :max="1440" />
      </el-form-item>
      <el-form-item label="登录接口限流（单 IP 次/分钟）">
        <el-input-number v-model="security.rate_limit_login_per_minute" :min="1" :max="1000" />
        <small>超过阈值直接返回 HTTP 429 与 Retry-After，前端进入冷却倒计时。</small>
      </el-form-item>
      <el-form-item label="图形验证码接口限流（单 IP 次/分钟）">
        <el-input-number v-model="security.rate_limit_captcha_per_minute" :min="1" :max="1000" />
      </el-form-item>
      <el-form-item label="修改密码接口限流（单 IP 次/分钟）">
        <el-input-number v-model="security.rate_limit_change_password_per_minute" :min="1" :max="1000" />
      </el-form-item>
      <el-form-item label="子系统授权校验限流（单 IP 次/分钟）">
        <el-input-number v-model="security.rate_limit_authorized_per_minute" :min="1" :max="10000" />
      </el-form-item>
      <el-form-item label="国密 SM2 传输加密状态">
        <div class="muted" style="font-size: 13px; line-height: 40px">
          SM2 传输加密：<strong>{{ casForm.sm2_enabled ? '已启用（配置文件控制）' : '未启用' }}</strong>
        </div>
      </el-form-item>
    </el-form>
  </div>

  <div class="panel">
    <h2>用户会话与 CAS 票据有效期</h2>
    <el-form label-position="top" class="form-grid">
      <el-form-item label="普通登录 SSO 会话有效期（分钟）">
        <el-input-number v-model="casForm.sso_session_minutes" :min="5" :max="43200" :step="30" />
        <small>当前设置 {{ formatMinutesHint(casForm.sso_session_minutes) }}，对后续新登录生效。</small>
      </el-form-item>
      <el-form-item label="记住登录 SSO 会话有效期（天）">
        <el-input-number v-model="casForm.sso_remember_days" :min="1" :max="30" />
        <small>勾选“保持登录”时的会话时长（须不小于普通登录时长），登录页文案将同步更新。</small>
      </el-form-item>
      <el-form-item label="单次 CAS 服务票据 ST 有效期（秒）">
        <el-input-number v-model="casForm.service_ticket_ttl" :min="30" :max="600" :step="10" />
        <small>业务系统回调校验 ST 票据的最长允许时间（30–600 秒，单次使用即销毁）。</small>
      </el-form-item>
      <el-form-item label="强制改密临时令牌有效期（分钟）">
        <el-input-number v-model="casForm.password_change_minutes" :min="5" :max="120" :step="5" />
        <small>首次登录、临时密码或密码过期进入改密页面的有效操作窗口。</small>
      </el-form-item>
    </el-form>
  </div>

  <div class="panel">
    <h2>登录页与门户主题外观</h2>
    <p class="muted" style="margin: -6px 0 16px; font-size: 13px">
      登录页与门户页共用同一套视觉主题；每套主题各自保存独立的自定义背景（支持图片或 MP4 视频），子系统图标与快捷菜单图标全局共用一份。
    </p>

    <div class="theme-grid">
      <button
        v-for="item in availableThemes"
        :key="item.id"
        type="button"
        class="theme-card"
        :class="{ active: activeTheme === item.id }"
        @click="activeTheme = item.id"
      >
        <div
          class="theme-swatch"
          :style="{ background: item.preview.bg, borderColor: item.preview.accent }"
        >
          <span class="swatch-panel" :style="{ background: item.preview.surface }" />
          <span class="swatch-btn" :style="{ background: item.preview.accent }" />
        </div>
        <div class="theme-card-body">
          <div class="theme-card-head">
            <strong>{{ item.name }}</strong>
            <el-tag v-if="activeTheme === item.id" size="small" type="primary">当前启用</el-tag>
          </div>
          <small>{{ item.description }}</small>
        </div>
      </button>
    </div>

    <el-form label-position="top" class="form-grid" style="margin-top: 20px">
      <el-form-item
        :label="`「${activeThemeInfo?.name || activeTheme}」登录页自定义背景（图片 / MP4）`"
      >
        <AssetPicker
          v-model="currentThemeBg.login_bg"
          category="backgrounds"
          placeholder="选择 backgrounds 目录下的背景图片或 MP4（留空使用主题默认）"
        />
      </el-form-item>
      <el-form-item
        :label="`「${activeThemeInfo?.name || activeTheme}」门户页自定义背景（图片 / MP4）`"
      >
        <AssetPicker
          v-model="currentThemeBg.portal_bg"
          category="backgrounds"
          placeholder="选择 backgrounds 目录下的背景图片或 MP4（留空使用主题默认）"
        />
      </el-form-item>
    </el-form>

    <div class="nginx-hint">
      <strong>静态资源目录：</strong><code>{{ assetsMeta.dir || 'data/assets' }}</code>
      <span class="muted">
        （对外前缀 <code>{{ assetsMeta.url_prefix }}</code>；生产部署可用 Nginx
        <code>location {{ assetsMeta.url_prefix }}/ { alias ...; }</code> 直接代理）
      </span>
    </div>
  </div>

  <div class="panel">
    <h2>统一认证门户品牌文案</h2>
    <el-form label-position="top" class="form-grid">
      <el-form-item label="登录页标题">
        <el-input v-model="branding.site_title" maxlength="128" />
      </el-form-item>
      <el-form-item label="门户首页标题">
        <el-input v-model="branding.portal_title" maxlength="128" />
      </el-form-item>
      <el-form-item label="主办单位 / 版权信息">
        <el-input v-model="branding.copyright" maxlength="200" />
      </el-form-item>
      <el-form-item label="技术支持说明（选填）">
        <el-input v-model="branding.support_text" maxlength="200" />
      </el-form-item>
      <el-form-item label="登录页温馨提示" class="full">
        <el-input v-model="branding.login_tips" type="textarea" :rows="3" maxlength="1000" />
      </el-form-item>
    </el-form>
  </div>
</template>

<style scoped>
.theme-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 14px;
}

.theme-card {
  text-align: left;
  background: var(--cas-surface-alt);
  border: 2px solid var(--cas-border);
  border-radius: 10px;
  padding: 14px;
  cursor: pointer;
  display: grid;
  gap: 12px;
  transition: border-color 0.2s, transform 0.15s;
}

.theme-card:hover {
  border-color: #60a5fa;
  transform: translateY(-1px);
}

.theme-card.active {
  border-color: #3b82f6;
  box-shadow: 0 0 0 2px rgba(59, 130, 246, 0.22);
}

.theme-swatch {
  height: 58px;
  border-radius: 6px;
  border: 1px solid;
  padding: 10px;
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  gap: 8px;
}

.swatch-panel {
  width: 54%;
  height: 100%;
  border-radius: 4px;
  opacity: 0.92;
}

.swatch-btn {
  width: 30%;
  height: 18px;
  border-radius: 4px;
}

.theme-card-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  color: var(--cas-text);
  margin-bottom: 4px;
}

.nginx-hint {
  margin-top: 14px;
  padding: 10px 14px;
  border-radius: 8px;
  background: var(--cas-surface-alt);
  border: 1px solid var(--cas-border);
  font-size: 12px;
  line-height: 1.6;
}

@media (max-width: 960px) {
  .theme-grid {
    grid-template-columns: 1fr;
  }
}
</style>
