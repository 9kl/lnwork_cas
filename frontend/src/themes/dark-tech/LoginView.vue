<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref, watch } from 'vue';
import { Lock, Refresh, User } from '@element-plus/icons-vue';
import type { LoginThemeProps } from '../types';
import AsyncError from '../../components/AsyncError.vue';
import defaultLoginBg from './assets/login-bg.jpg';

const props = defineProps<LoginThemeProps>();
const emit = defineEmits<{ submit: []; refreshCaptcha: [] }>();

const canvasRef = ref<HTMLCanvasElement | null>(null);
const cardRef = ref<HTMLElement | null>(null);
const errorShake = ref(false);
const cardPointer = ref({ x: 50, y: 18, active: false });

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

const cardGlowStyle = computed(() => ({
  '--mx': `${cardPointer.value.x}%`,
  '--my': `${cardPointer.value.y}%`,
  '--glow-opacity': cardPointer.value.active ? '1' : '0',
}));

function handleCardMove(e: MouseEvent) {
  const el = cardRef.value;
  if (!el) return;
  const rect = el.getBoundingClientRect();
  cardPointer.value = {
    x: ((e.clientX - rect.left) / rect.width) * 100,
    y: ((e.clientY - rect.top) / rect.height) * 100,
    active: true,
  };
}

function handleCardLeave() {
  cardPointer.value = { ...cardPointer.value, active: false };
}

const tipText = computed(
  () =>
    (props.branding.login_tips || '').trim() ||
    '1、用户名不区分大小写；2、首次登录或密码过期后须立即修改密码；3、忘记密码请联系管理员重置动态临时密码。',
);

// Subtle interactive cyber-constellation nodes
let rafId = 0;
let cleanup: (() => void) | null = null;

onMounted(() => {
  const canvas = canvasRef.value;
  if (!canvas) return;
  const ctx = canvas.getContext('2d');
  if (!ctx) return;

  if (window.matchMedia?.('(prefers-reduced-motion: reduce)').matches) return;

  let width = 0;
  let height = 0;
  let dpr = 1;
  const pointer = { x: -9999, y: -9999, tx: -9999, ty: -9999, active: false };

  interface NodePt {
    x: number;
    y: number;
    vx: number;
    vy: number;
    r: number;
    alpha: number;
  }
  const nodes: NodePt[] = [];

  function init() {
    nodes.length = 0;
    const count = Math.min(64, Math.max(32, Math.floor((width * height) / 26000)));
    for (let i = 0; i < count; i++) {
      nodes.push({
        x: Math.random() * width,
        y: Math.random() * height,
        vx: (Math.random() - 0.5) * 0.34,
        vy: (Math.random() - 0.5) * 0.34,
        r: 1.2 + Math.random() * 1.8,
        alpha: 0.25 + Math.random() * 0.45,
      });
    }
  }

  function resize() {
    if (!canvas) return;
    dpr = Math.min(window.devicePixelRatio || 1, 2);
    width = window.innerWidth;
    height = window.innerHeight;
    canvas.width = Math.floor(width * dpr);
    canvas.height = Math.floor(height * dpr);
    canvas.style.width = `${width}px`;
    canvas.style.height = `${height}px`;
    ctx!.setTransform(dpr, 0, 0, dpr, 0, 0);
    if (!nodes.length) init();
  }

  function onMove(e: PointerEvent) {
    pointer.tx = e.clientX;
    pointer.ty = e.clientY;
    if (!pointer.active) {
      pointer.x = e.clientX;
      pointer.y = e.clientY;
      pointer.active = true;
    }
  }

  function onLeave() {
    pointer.active = false;
  }

  resize();
  window.addEventListener('resize', resize, { passive: true });
  window.addEventListener('pointermove', onMove, { passive: true });
  window.addEventListener('pointerleave', onLeave, { passive: true });
  cleanup = () => {
    window.removeEventListener('resize', resize);
    window.removeEventListener('pointermove', onMove);
    window.removeEventListener('pointerleave', onLeave);
  };

  function tick() {
    ctx!.clearRect(0, 0, width, height);
    if (pointer.active) {
      pointer.x += (pointer.tx - pointer.x) * 0.12;
      pointer.y += (pointer.ty - pointer.y) * 0.12;
    }

    for (let i = 0; i < nodes.length; i++) {
      const n = nodes[i];
      if (pointer.active) {
        const dx = pointer.x - n.x;
        const dy = pointer.y - n.y;
        const dist = Math.hypot(dx, dy);
        if (dist < 190 && dist > 1) {
          const pull = (1 - dist / 190) * 0.04;
          n.vx += (dx / dist) * pull;
          n.vy += (dy / dist) * pull;
        }
      }
      n.vx *= 0.985;
      n.vy *= 0.985;
      n.x += n.vx;
      n.y += n.vy;
      if (n.x < -10) n.x = width + 10;
      else if (n.x > width + 10) n.x = -10;
      if (n.y < -10) n.y = height + 10;
      else if (n.y > height + 10) n.y = -10;

      ctx!.fillStyle = `rgba(96, 165, 250, ${n.alpha})`;
      ctx!.beginPath();
      ctx!.arc(n.x, n.y, n.r, 0, Math.PI * 2);
      ctx!.fill();

      for (let j = i + 1; j < nodes.length; j++) {
        const m = nodes[j];
        const d = Math.hypot(n.x - m.x, n.y - m.y);
        if (d < 130) {
          ctx!.strokeStyle = `rgba(56, 189, 248, ${(1 - d / 130) * 0.15})`;
          ctx!.lineWidth = 0.8;
          ctx!.beginPath();
          ctx!.moveTo(n.x, n.y);
          ctx!.lineTo(m.x, m.y);
          ctx!.stroke();
        }
      }

      if (pointer.active) {
        const dp = Math.hypot(pointer.x - n.x, pointer.y - n.y);
        if (dp < 165) {
          ctx!.strokeStyle = `rgba(125, 211, 252, ${(1 - dp / 165) * 0.24})`;
          ctx!.lineWidth = 0.9;
          ctx!.beginPath();
          ctx!.moveTo(n.x, n.y);
          ctx!.lineTo(pointer.x, pointer.y);
          ctx!.stroke();
        }
      }
    }

    rafId = requestAnimationFrame(tick);
  }

  rafId = requestAnimationFrame(tick);
});

onUnmounted(() => {
  if (rafId) cancelAnimationFrame(rafId);
  cleanup?.();
});
</script>

<template>
  <div class="dt-login-page" :style="imageStyle">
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
    <canvas ref="canvasRef" class="dt-canvas" aria-hidden="true" />

    <div class="dt-shell">
      <section class="dt-hero">
        <div class="dt-brand">
          <div class="dt-brand-logo">
            <img src="/apple-touch-icon.png" alt="Logo" />
          </div>
          <div>
            <div class="dt-brand-name">{{ branding.site_title || '领数云统一身份认证' }}</div>
            <div class="dt-brand-sub">CAS 3.0 SINGLE SIGN-ON</div>
          </div>
        </div>

        <h2 class="dt-headline">一次认证，全网安全通行</h2>
        <p class="dt-desc">
          统一身份目录、标准化 CAS 3.0 票据认证、国密 SM2 凭据加密传输、动态临时密码与全生命周期密码安全治理。
        </p>

        <div class="dt-feature-grid">
          <div class="dt-feature-item">
            <span class="dt-feature-dot" />
            <div>
              <strong>CAS 3.0 协议</strong>
              <small>标准化单点登录与 SLO 单点登出</small>
            </div>
          </div>
          <div class="dt-feature-item">
            <span class="dt-feature-dot cyan" />
            <div>
              <strong>国密 SM2 传输</strong>
              <small>端到端非对称加密防明文窃听</small>
            </div>
          </div>
          <div class="dt-feature-item">
            <span class="dt-feature-dot emerald" />
            <div>
              <strong>动态临时密码</strong>
              <small>重置密码限时有效，首次强制改密</small>
            </div>
          </div>
          <div class="dt-feature-item">
            <span class="dt-feature-dot indigo" />
            <div>
              <strong>防爆破与审计</strong>
              <small>图形验证码、IP 限流与全链路日志</small>
            </div>
          </div>
        </div>

        <div class="dt-tips">
          <div class="dt-tips-title">安全提示</div>
          <p>{{ tipText }}</p>
        </div>
      </section>

      <section
        ref="cardRef"
        class="dt-card"
        :class="{ shake: errorShake }"
        :style="cardGlowStyle"
        @mousemove="handleCardMove"
        @mouseleave="handleCardLeave"
      >
        <div class="dt-card-glow" aria-hidden="true" />

        <div class="dt-card-head">
          <span class="dt-card-tag">统一身份认证</span>
          <h1>账号登录</h1>
          <p v-if="serviceParam" class="dt-hint" :title="serviceParam">
            正在为接入系统进行单点认证
          </p>
          <p v-else class="dt-hint">登录统一应用门户或安全管理控制台</p>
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
            <div class="dt-captcha-row">
              <el-input
                v-model="form.captchaCode"
                size="large"
                placeholder="输入右侧字符"
                maxlength="8"
              />
              <button
                type="button"
                tabindex="-1"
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
            <span v-if="sm2Enabled" class="dt-sm2">
              <span class="dt-sm2-dot" />
              SM2 加密保护
            </span>
          </div>

          <el-button
            type="primary"
            native-type="submit"
            size="large"
            class="dt-submit-btn"
            :loading="loading"
            :disabled="cooldownSeconds > 0"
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
  background-color: #060d1f;
  isolation: isolate;
  overflow: hidden;
}

.dt-bg-video {
  position: fixed;
  inset: 0;
  width: 100%;
  height: 100%;
  object-fit: cover;
  z-index: -3;
}

.dt-bg-scrim {
  position: fixed;
  inset: 0;
  z-index: -2;
  background: linear-gradient(
    128deg,
    rgba(6, 13, 31, 0.44) 0%,
    rgba(9, 17, 36, 0.62) 55%,
    rgba(6, 13, 31, 0.72) 100%
  );
  pointer-events: none;
}

.dt-canvas {
  position: fixed;
  inset: 0;
  z-index: -1;
  pointer-events: none;
}

.dt-shell {
  position: relative;
  z-index: 1;
  margin: auto;
  width: 100%;
  max-width: 1020px;
  display: grid;
  grid-template-columns: 1.12fr 0.88fr;
  gap: 44px;
  align-items: center;
}

.dt-brand {
  display: inline-flex;
  align-items: center;
  gap: 14px;
}

.dt-brand-logo {
  width: 48px;
  height: 48px;
  border-radius: 13px;
  padding: 7px;
  background: rgba(255, 255, 255, 0.94);
  box-shadow: 0 8px 24px rgba(37, 99, 235, 0.35);
  display: grid;
  place-items: center;
}

.dt-brand-logo img {
  width: 100%;
  height: 100%;
  object-fit: contain;
}

.dt-brand-name {
  font-size: 20px;
  font-weight: 700;
  color: #f8fafc;
  letter-spacing: 0.02em;
}

.dt-brand-sub {
  font-size: 11px;
  letter-spacing: 0.14em;
  color: #7dd3fc;
  margin-top: 2px;
}

.dt-headline {
  font-size: clamp(28px, 3vw, 38px);
  line-height: 1.28;
  margin: 26px 0 14px;
  font-weight: 700;
  background: linear-gradient(120deg, #ffffff 10%, #bae6fd 60%, #60a5fa 100%);
  -webkit-background-clip: text;
  background-clip: text;
  color: transparent;
}

.dt-desc {
  color: #cbd5e1;
  line-height: 1.75;
  margin: 0 0 24px;
  font-size: 14.5px;
}

.dt-feature-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 12px;
  margin-bottom: 22px;
}

.dt-feature-item {
  display: flex;
  align-items: flex-start;
  gap: 10px;
  padding: 12px 14px;
  border-radius: 12px;
  background: rgba(15, 23, 42, 0.52);
  backdrop-filter: blur(12px);
  border: 1px solid rgba(148, 163, 184, 0.18);
}

.dt-feature-dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  margin-top: 6px;
  flex-shrink: 0;
  background: #3b82f6;
  box-shadow: 0 0 10px #3b82f6;
}

.dt-feature-dot.cyan {
  background: #38bdf8;
  box-shadow: 0 0 10px #38bdf8;
}

.dt-feature-dot.emerald {
  background: #34d399;
  box-shadow: 0 0 10px #34d399;
}

.dt-feature-dot.indigo {
  background: #818cf8;
  box-shadow: 0 0 10px #818cf8;
}

.dt-feature-item strong {
  display: block;
  font-size: 13.5px;
  color: #f1f5f9;
  margin-bottom: 2px;
}

.dt-feature-item small {
  font-size: 12px;
  color: #94a3b8;
  line-height: 1.45;
}

.dt-tips {
  background: rgba(15, 23, 42, 0.56);
  backdrop-filter: blur(12px);
  border: 1px solid rgba(148, 163, 184, 0.18);
  border-radius: 12px;
  padding: 13px 16px;
}

.dt-tips-title {
  font-size: 12px;
  font-weight: 600;
  color: #fbbf24;
  margin-bottom: 5px;
}

.dt-tips p {
  margin: 0;
  font-size: 12.5px;
  color: #cbd5e1;
  line-height: 1.65;
}

/* Right Glass Login Card */
.dt-card {
  position: relative;
  background: linear-gradient(
    152deg,
    rgba(17, 26, 46, 0.82),
    rgba(11, 18, 34, 0.9)
  );
  backdrop-filter: blur(20px) saturate(155%);
  -webkit-backdrop-filter: blur(20px) saturate(155%);
  border: 1px solid rgba(147, 197, 253, 0.24);
  border-radius: 18px;
  padding: 34px 34px 30px;
  box-shadow:
    0 24px 60px rgba(0, 0, 0, 0.55),
    inset 0 1px 1px rgba(255, 255, 255, 0.16);
  overflow: hidden;
  animation: dt-enter 0.55s cubic-bezier(0.22, 1, 0.36, 1) both;
}

.dt-card::before {
  content: '';
  position: absolute;
  top: 0;
  left: 16%;
  right: 16%;
  height: 1.5px;
  background: linear-gradient(90deg, transparent, rgba(96, 165, 250, 0.85), transparent);
}

.dt-card-glow {
  position: absolute;
  inset: 0;
  pointer-events: none;
  opacity: var(--glow-opacity, 0);
  transition: opacity 0.3s ease;
  background: radial-gradient(
    260px circle at var(--mx, 50%) var(--my, 18%),
    rgba(59, 130, 246, 0.18),
    transparent 70%
  );
}

.dt-card.shake {
  animation: dt-shake 0.42s cubic-bezier(0.36, 0.07, 0.19, 0.97) both;
}

@keyframes dt-enter {
  from {
    opacity: 0;
    transform: translateY(16px) scale(0.98);
  }
  to {
    opacity: 1;
    transform: translateY(0) scale(1);
  }
}

@keyframes dt-shake {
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

.dt-card-head {
  position: relative;
  margin-bottom: 22px;
}

.dt-card-tag {
  display: inline-block;
  font-size: 11px;
  font-weight: 600;
  color: #7dd3fc;
  padding: 2px 10px;
  border-radius: 999px;
  background: rgba(56, 189, 248, 0.12);
  border: 1px solid rgba(56, 189, 248, 0.32);
  margin-bottom: 10px;
}

.dt-card-head h1 {
  font-size: 24px;
  margin: 0 0 6px;
  color: #f8fafc;
}

.dt-hint {
  margin: 0;
  font-size: 13px;
  color: #94a3b8;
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
  border-radius: 8px;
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
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-size: 12px;
  color: #4ade80;
  padding: 2px 8px;
  border-radius: 999px;
  background: rgba(34, 197, 94, 0.12);
  border: 1px solid rgba(74, 222, 128, 0.3);
}

.dt-sm2-dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: #4ade80;
  box-shadow: 0 0 8px #4ade80;
}

.dt-submit-btn {
  width: 100%;
  margin-top: 16px;
  height: 44px;
  font-size: 15px;
  font-weight: 600;
  border: none;
  background: linear-gradient(135deg, #2563eb 0%, #0ea5e9 100%);
  box-shadow: 0 10px 26px rgba(37, 99, 235, 0.36);
  transition: transform 0.2s ease, box-shadow 0.2s ease;
}

.dt-submit-btn:hover:not(:disabled) {
  transform: translateY(-1px);
  box-shadow: 0 14px 32px rgba(14, 165, 233, 0.45);
}

.dt-footer {
  position: relative;
  z-index: 1;
  text-align: center;
  font-size: 12px;
  color: #94a3b8;
  padding-top: 20px;
}

@media (max-width: 860px) {
  .dt-shell {
    grid-template-columns: 1fr;
    max-width: 440px;
  }
  .dt-hero {
    display: none;
  }
}
</style>
