<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref, watch } from 'vue';
import type { LoginThemeProps } from '../types';
import suiningLogo from './assets/suining-logo.jpg';
import iconUsername from './assets/icon-username.png';
import iconPassword from './assets/icon-password.png';
import iconCaptcha from './assets/icon-captcha.png';

const props = defineProps<LoginThemeProps>();
const emit = defineEmits<{ submit: []; refreshCaptcha: [] }>();

const showPassword = ref(false);
const errorShake = ref(false);
const canvasRef = ref<HTMLCanvasElement | null>(null);
const boxRef = ref<HTMLElement | null>(null);

// Card-local pointer spotlight
const cardPointer = ref({ x: 50, y: 20, active: false });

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

const effectiveBgUrl = computed(
  () => props.theme.login_bg_url || '/assets/backgrounds/zitonggou-login-bg.png',
);
const isVideo = computed(
  () => props.theme.login_bg_type === 'video' && Boolean(props.theme.login_bg_url),
);

const pageStyle = computed(() =>
  !isVideo.value
    ? {
        backgroundImage: `url(${effectiveBgUrl.value})`,
        backgroundRepeat: 'no-repeat',
        backgroundPosition: 'center center',
        backgroundSize: 'cover',
      }
    : {},
);

const cardGlowStyle = computed(() => ({
  '--card-mx': `${cardPointer.value.x}%`,
  '--card-my': `${cardPointer.value.y}%`,
  '--card-glow-opacity': cardPointer.value.active ? '1' : '0',
}));

function handleCardMove(e: MouseEvent) {
  const el = boxRef.value;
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

const tipLines = computed(() => {
  const raw = (props.branding.login_tips || '').trim();
  if (!raw) {
    return [
      '1、用户名与验证码均不区分大小写',
      '2、首次登录或密码过期后须立即修改密码',
      '3、忘记密码请联系系统管理员重置动态临时密码',
    ];
  }
  return raw
    .split(/[;\n；]+/)
    .map((s) => s.trim())
    .filter(Boolean);
});

// ---- Antigravity-inspired magnetic cursor-following particle field ----
interface FieldParticle {
  x: number;
  y: number;
  vx: number;
  vy: number;
  baseSize: number;
  phase: number;
  speed: number;
  color: string;
  alpha: number;
}

interface TrailSpark {
  x: number;
  y: number;
  vx: number;
  vy: number;
  size: number;
  life: number;
  maxLife: number;
  color: string;
}

let rafId = 0;
let cleanupListeners: (() => void) | null = null;

onMounted(() => {
  const canvas = canvasRef.value;
  if (!canvas) return;
  const ctx = canvas.getContext('2d');
  if (!ctx) return;

  const prefersReduced =
    typeof window !== 'undefined' &&
    window.matchMedia &&
    window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  if (prefersReduced) return;

  const palette = ['#e0f7ff', '#7dd3fc', '#38bdf8', '#22d3ee', '#93c5fd'];
  let width = 0;
  let height = 0;
  let dpr = 1;

  const pointer = { x: -9999, y: -9999, tx: -9999, ty: -9999, active: false, vx: 0, vy: 0 };
  const particles: FieldParticle[] = [];
  const sparks: TrailSpark[] = [];

  function initParticles() {
    particles.length = 0;
    const count = Math.min(96, Math.max(46, Math.floor((width * height) / 18500)));
    for (let i = 0; i < count; i++) {
      particles.push({
        x: Math.random() * width,
        y: Math.random() * height,
        vx: (Math.random() - 0.5) * 0.35,
        vy: -(0.18 + Math.random() * 0.45),
        baseSize: 1.4 + Math.random() * 2.4,
        phase: Math.random() * Math.PI * 2,
        speed: 0.008 + Math.random() * 0.015,
        color: palette[i % palette.length],
        alpha: 0.32 + Math.random() * 0.5,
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
    if (particles.length === 0) initParticles();
  }

  let lastSparkTime = 0;
  function onPointerMove(e: PointerEvent) {
    const dx = pointer.active ? e.clientX - pointer.tx : 0;
    const dy = pointer.active ? e.clientY - pointer.ty : 0;
    pointer.tx = e.clientX;
    pointer.ty = e.clientY;
    pointer.vx = dx;
    pointer.vy = dy;
    if (!pointer.active) {
      pointer.x = e.clientX;
      pointer.y = e.clientY;
      pointer.active = true;
    }

    const now = performance.now();
    const speed = Math.hypot(dx, dy);
    if (speed > 2 && now - lastSparkTime > 24 && sparks.length < 48) {
      lastSparkTime = now;
      sparks.push({
        x: e.clientX + (Math.random() - 0.5) * 14,
        y: e.clientY + (Math.random() - 0.5) * 14,
        vx: dx * 0.06 + (Math.random() - 0.5) * 0.8,
        vy: dy * 0.06 - (0.45 + Math.random() * 0.85),
        size: 1.4 + Math.random() * 2.2,
        life: 0,
        maxLife: 34 + Math.random() * 26,
        color: palette[Math.floor(Math.random() * palette.length)],
      });
    }
  }

  function onPointerLeave() {
    pointer.active = false;
  }

  resize();
  window.addEventListener('resize', resize, { passive: true });
  window.addEventListener('pointermove', onPointerMove, { passive: true });
  window.addEventListener('pointerleave', onPointerLeave, { passive: true });
  cleanupListeners = () => {
    window.removeEventListener('resize', resize);
    window.removeEventListener('pointermove', onPointerMove);
    window.removeEventListener('pointerleave', onPointerLeave);
  };

  const INTERACT_RADIUS = 215;
  const LINK_RADIUS = 132;

  function render(time: number) {
    ctx!.clearRect(0, 0, width, height);

    // Smooth spring cursor tracking
    if (pointer.active) {
      pointer.x += (pointer.tx - pointer.x) * 0.14;
      pointer.y += (pointer.ty - pointer.y) * 0.14;

      // Ambient Antigravity cursor halo
      const halo = ctx!.createRadialGradient(
        pointer.x,
        pointer.y,
        0,
        pointer.x,
        pointer.y,
        240,
      );
      halo.addColorStop(0, 'rgba(56, 189, 248, 0.20)');
      halo.addColorStop(0.45, 'rgba(37, 99, 235, 0.09)');
      halo.addColorStop(1, 'rgba(14, 165, 233, 0)');
      ctx!.fillStyle = halo;
      ctx!.beginPath();
      ctx!.arc(pointer.x, pointer.y, 240, 0, Math.PI * 2);
      ctx!.fill();
    }

    const nearCursor: FieldParticle[] = [];

    for (let i = 0; i < particles.length; i++) {
      const p = particles[i];
      p.phase += p.speed;

      // Weightless antigravity upward drift + gentle wave sway
      p.vx += Math.sin(p.phase + time * 0.0004) * 0.004;
      p.vy += (-0.28 - p.vy) * 0.015;

      let proximityBoost = 0;
      if (pointer.active) {
        const dx = pointer.x - p.x;
        const dy = pointer.y - p.y;
        const dist = Math.hypot(dx, dy);
        if (dist < INTERACT_RADIUS && dist > 1) {
          const factor = 1 - dist / INTERACT_RADIUS;
          proximityBoost = factor;
          nearCursor.push(p);

          // Magnetic orbital attraction + soft inner repulsion core
          const nx = dx / dist;
          const ny = dy / dist;
          if (dist > 46) {
            // Pull gently toward orbit + tangential swirl
            p.vx += (nx * 0.095 - ny * 0.075) * factor;
            p.vy += (ny * 0.095 + nx * 0.075) * factor;
          } else {
            // Soft cushion near cursor center so particles orbit instead of collapsing
            p.vx -= nx * 0.22 * factor;
            p.vy -= ny * 0.22 * factor;
          }
        }
      }

      // Gentle velocity damping
      p.vx *= 0.965;
      p.vy *= 0.975;
      p.x += p.vx;
      p.y += p.vy;

      // Wrap around viewport smoothly
      if (p.y < -16) {
        p.y = height + 16;
        p.x = Math.random() * width;
      } else if (p.y > height + 16) {
        p.y = -16;
      }
      if (p.x < -16) p.x = width + 16;
      else if (p.x > width + 16) p.x = -16;

      const radius = p.baseSize * (1 + proximityBoost * 0.85);
      const alpha = Math.min(1, p.alpha + proximityBoost * 0.45);

      ctx!.save();
      ctx!.globalAlpha = alpha;
      ctx!.fillStyle = p.color;
      if (proximityBoost > 0.2) {
        ctx!.shadowColor = '#38bdf8';
        ctx!.shadowBlur = 12 * proximityBoost;
      }
      ctx!.beginPath();
      ctx!.arc(p.x, p.y, radius, 0, Math.PI * 2);
      ctx!.fill();
      ctx!.restore();
    }

    // Draw luminous constellation filaments among cursor-excited particles
    if (pointer.active && nearCursor.length > 1) {
      ctx!.lineWidth = 0.9;
      for (let i = 0; i < nearCursor.length; i++) {
        const a = nearCursor[i];
        // Fine thread to cursor ring
        const dPtr = Math.hypot(pointer.x - a.x, pointer.y - a.y);
        if (dPtr < 150) {
          ctx!.strokeStyle = `rgba(125, 211, 252, ${(1 - dPtr / 150) * 0.24})`;
          ctx!.beginPath();
          ctx!.moveTo(a.x, a.y);
          ctx!.lineTo(pointer.x, pointer.y);
          ctx!.stroke();
        }
        // Inter-particle constellation lines
        for (let j = i + 1; j < nearCursor.length; j++) {
          const b = nearCursor[j];
          const d = Math.hypot(a.x - b.x, a.y - b.y);
          if (d < LINK_RADIUS) {
            ctx!.strokeStyle = `rgba(183, 238, 255, ${(1 - d / LINK_RADIUS) * 0.28})`;
            ctx!.beginPath();
            ctx!.moveTo(a.x, a.y);
            ctx!.lineTo(b.x, b.y);
            ctx!.stroke();
          }
        }
      }
    }

    // Update & draw rising trail sparks
    for (let i = sparks.length - 1; i >= 0; i--) {
      const s = sparks[i];
      s.life += 1;
      if (s.life >= s.maxLife) {
        sparks.splice(i, 1);
        continue;
      }
      s.x += s.vx;
      s.y += s.vy;
      s.vy -= 0.015; // antigravity buoyancy
      const ratio = 1 - s.life / s.maxLife;
      ctx!.save();
      ctx!.globalAlpha = ratio * 0.85;
      ctx!.fillStyle = s.color;
      ctx!.shadowColor = '#38bdf8';
      ctx!.shadowBlur = 10;
      ctx!.beginPath();
      ctx!.arc(s.x, s.y, s.size * ratio, 0, Math.PI * 2);
      ctx!.fill();
      ctx!.restore();
    }

    rafId = requestAnimationFrame(render);
  }

  rafId = requestAnimationFrame(render);
});

onUnmounted(() => {
  if (rafId) cancelAnimationFrame(rafId);
  cleanupListeners?.();
});
</script>

<template>
  <div class="ztg-login-page" :style="pageStyle">
    <video
      v-if="isVideo"
      class="ztg-bg-video"
      :src="effectiveBgUrl"
      autoplay
      muted
      loop
      playsinline
    />
    <!-- Subtle vignette scrim preserving reservoir scene clarity while boosting contrast -->
    <div class="ztg-scene-scrim" />
    <!-- Antigravity-style interactive magnetic particle canvas -->
    <canvas ref="canvasRef" class="ztg-motion-canvas" aria-hidden="true" />

    <header class="ztg-header">
      <div class="ztg-brand-wrap">
        <img :src="suiningLogo" alt="Logo" class="ztg-logo" />
        <div class="ztg-brand-titles">
          <h1 class="ztg-title">{{ branding.site_title || '梓桐沟水库管理中心' }}</h1>
          <span class="ztg-subtitle">统一身份认证中心</span>
        </div>
      </div>
    </header>

    <main class="ztg-content">
      <section
        ref="boxRef"
        class="ztg-box"
        :class="{ shake: errorShake }"
        :style="cardGlowStyle"
        @mousemove="handleCardMove"
        @mouseleave="handleCardLeave"
      >
        <div class="ztg-box-glow" aria-hidden="true" />

        <div class="ztg-box-head">
          <span class="ztg-box-pill">CAS 3.0 单点登录</span>
          <h2>账户登录</h2>
          <p v-if="serviceParam" class="ztg-service-hint" :title="serviceParam">
            正在进行业务子系统单点认证接入
          </p>
          <p v-else class="ztg-box-desc">一次认证，安全通行各业务系统</p>
        </div>

        <transition name="ztg-fade">
          <p v-if="error" class="ztg-error" role="alert">
            <span class="ztg-error-dot" />
            <span>{{ error }}</span>
          </p>
        </transition>

        <form @submit.prevent="emit('submit')" class="ztg-form">
          <div class="ztg-input-group">
            <div
              class="ztg-icon-box"
              :style="{ backgroundImage: `url(${iconUsername})` }"
            />
            <input
              v-model="form.username"
              type="text"
              placeholder="请输入用户名"
              autocomplete="username"
              maxlength="64"
            />
            <button
              v-if="form.username"
              type="button"
              tabindex="-1"
              class="ztg-input-action"
              title="清空用户名"
              aria-label="清空用户名"
              @click="form.username = ''"
            >
              ×
            </button>
          </div>

          <div class="ztg-input-group">
            <div
              class="ztg-icon-box"
              :style="{ backgroundImage: `url(${iconPassword})` }"
            />
            <input
              v-model="form.password"
              :type="showPassword ? 'text' : 'password'"
              placeholder="请输入登录密码"
              autocomplete="current-password"
              maxlength="128"
            />
            <button
              type="button"
              tabindex="-1"
              class="ztg-input-action eye"
              :title="showPassword ? '隐藏密码' : '显示密码'"
              :aria-label="showPassword ? '隐藏密码' : '显示密码'"
              @click="showPassword = !showPassword"
            >
              <svg v-if="showPassword" viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2">
                <path d="M17.94 17.94A10.07 10.07 0 0 1 12 20c-7 0-11-8-11-8a18.45 18.45 0 0 1 5.06-5.94" />
                <path d="M9.9 4.24A9.12 9.12 0 0 1 12 4c7 0 11 8 11 8a18.5 18.5 0 0 1-2.16 3.19" />
                <line x1="1" y1="1" x2="23" y2="23" />
              </svg>
              <svg v-else viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2">
                <path d="M1 12s4-8 11-8 11 8 11 8-4 8-11 8-11-8-11-8z" />
                <circle cx="12" cy="12" r="3" />
              </svg>
            </button>
          </div>

          <div v-if="showCaptcha" class="ztg-captcha-row">
            <div class="ztg-input-group ztg-captcha-input">
              <div
                class="ztg-icon-box"
                :style="{ backgroundImage: `url(${iconCaptcha})` }"
              />
              <input
                v-model="form.captchaCode"
                type="text"
                placeholder="请输入验证码"
                maxlength="8"
              />
            </div>
            <img
              v-if="captchaImage"
              :src="captchaImage"
              alt="验证码"
              class="ztg-captcha-img"
              title="点击刷新验证码"
              @click="emit('refreshCaptcha')"
            />
          </div>

          <div class="ztg-remember-row">
            <label class="ztg-remember">
              <input v-model="form.rememberMe" type="checkbox" />
              <span>{{ rememberLabel }}</span>
            </label>
            <span v-if="sm2Enabled" class="ztg-sm2">
              <span class="ztg-sm2-dot" />
              SM2 国密保护
            </span>
          </div>

          <button
            type="submit"
            class="ztg-submit"
            :disabled="loading || cooldownSeconds > 0"
          >
            <span v-if="loading" class="ztg-spinner" />
            <span>
              {{
                cooldownSeconds > 0
                  ? `请 ${cooldownSeconds} 秒后重试`
                  : loading
                    ? '身份核验中...'
                    : '立 即 登 录'
              }}
            </span>
          </button>
        </form>

        <div class="ztg-tips">
          <div class="ztg-tips-title">温馨提示</div>
          <div class="ztg-tips-body">
            <div v-for="(line, idx) in tipLines" :key="idx">{{ line }}</div>
          </div>
        </div>
      </section>
    </main>

    <footer class="ztg-footer">
      <div>主办单位：{{ branding.copyright || '遂宁市船山区水利局' }}</div>
      <div v-if="branding.support_text">技术支持：{{ branding.support_text }}</div>
    </footer>
  </div>
</template>

<style scoped>
.ztg-login-page {
  position: relative;
  min-height: 100dvh;
  display: flex;
  flex-direction: column;
  background-color: #061830;
  color: #ffffff;
  font-family: 'Microsoft YaHei', sans-serif;
  isolation: isolate;
  overflow: hidden;
}

.ztg-bg-video {
  position: fixed;
  inset: 0;
  width: 100%;
  height: 100%;
  object-fit: cover;
  z-index: -3;
}

.ztg-scene-scrim {
  position: fixed;
  inset: 0;
  z-index: -2;
  background: radial-gradient(
    ellipse at 76% 50%,
    rgba(6, 26, 56, 0.16) 0%,
    rgba(4, 18, 40, 0.42) 100%
  );
  pointer-events: none;
}

.ztg-motion-canvas {
  position: fixed;
  inset: 0;
  z-index: 0;
  pointer-events: none;
}

.ztg-header,
.ztg-content,
.ztg-footer {
  position: relative;
  z-index: 1;
}

.ztg-header {
  height: 84px;
  display: flex;
  align-items: center;
  padding: 0 32px;
}

.ztg-brand-wrap {
  display: inline-flex;
  align-items: center;
  gap: 14px;
}

.ztg-logo {
  width: 58px;
  height: 58px;
  border-radius: 50%;
  object-fit: cover;
  border: 2px solid rgba(183, 238, 255, 0.55);
  box-shadow: 0 4px 18px rgba(0, 0, 0, 0.38);
}

.ztg-brand-titles {
  display: flex;
  align-items: baseline;
  gap: 14px;
}

.ztg-title {
  margin: 0;
  font-size: 30px;
  font-weight: 700;
  color: #ffffff;
  white-space: nowrap;
  letter-spacing: 0.02em;
  text-shadow: 0 2px 12px rgba(0, 14, 38, 0.55);
}

.ztg-subtitle {
  font-size: 19px;
  color: #cdeaff;
  white-space: nowrap;
  padding-left: 14px;
  border-left: 1px solid rgba(183, 238, 255, 0.4);
  text-shadow: 0 1px 8px rgba(0, 14, 38, 0.45);
}

.ztg-content {
  flex: 1;
  display: flex;
  align-items: center;
  justify-content: flex-end;
  padding: 20px 9vw;
}

/* Liquid Glass Login Card */
.ztg-box {
  position: relative;
  width: 404px;
  max-width: 100%;
  border-radius: 20px;
  padding: 30px 34px 26px;
  background: linear-gradient(
    148deg,
    rgba(16, 102, 214, 0.34) 0%,
    rgba(8, 42, 92, 0.56) 52%,
    rgba(12, 74, 148, 0.38) 100%
  );
  backdrop-filter: blur(22px) saturate(165%);
  -webkit-backdrop-filter: blur(22px) saturate(165%);
  border: 1px solid rgba(132, 214, 255, 0.45);
  box-shadow:
    0 24px 60px rgba(2, 12, 32, 0.5),
    0 0 36px rgba(56, 189, 248, 0.14),
    inset 0 1px 1px rgba(255, 255, 255, 0.38),
    inset 0 -1px 1px rgba(56, 189, 248, 0.18);
  overflow: hidden;
  animation: ztg-card-enter 0.65s cubic-bezier(0.22, 1, 0.36, 1) both;
}

.ztg-box::before {
  content: '';
  position: absolute;
  top: 0;
  left: 14%;
  right: 14%;
  height: 1.5px;
  background: linear-gradient(
    90deg,
    transparent,
    rgba(186, 238, 255, 0.9),
    transparent
  );
  pointer-events: none;
}

.ztg-box-glow {
  position: absolute;
  inset: 0;
  pointer-events: none;
  opacity: var(--card-glow-opacity, 0);
  transition: opacity 0.35s ease;
  background: radial-gradient(
    280px circle at var(--card-mx, 50%) var(--card-my, 20%),
    rgba(125, 211, 252, 0.22),
    rgba(56, 189, 248, 0.06) 45%,
    transparent 72%
  );
}

.ztg-box.shake {
  animation: ztg-shake 0.42s cubic-bezier(0.36, 0.07, 0.19, 0.97) both;
}

@keyframes ztg-card-enter {
  from {
    opacity: 0;
    transform: translateY(20px) scale(0.97);
  }
  to {
    opacity: 1;
    transform: translateY(0) scale(1);
  }
}

@keyframes ztg-shake {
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
    transform: translateX(-6px);
  }
  40%,
  60% {
    transform: translateX(6px);
  }
}

.ztg-box-head {
  position: relative;
  text-align: center;
  margin-bottom: 22px;
}

.ztg-box-pill {
  display: inline-block;
  padding: 3px 12px;
  border-radius: 999px;
  font-size: 11px;
  font-weight: 600;
  letter-spacing: 0.08em;
  color: #bae6fd;
  background: rgba(56, 189, 248, 0.16);
  border: 1px solid rgba(125, 211, 252, 0.38);
  margin-bottom: 10px;
}

.ztg-box h2 {
  margin: 0;
  font-size: 25px;
  font-weight: 700;
  letter-spacing: 0.04em;
  color: #ffffff;
  text-shadow: 0 2px 10px rgba(0, 20, 56, 0.35);
}

.ztg-box-desc,
.ztg-service-hint {
  margin: 6px 0 0;
  font-size: 12.5px;
  color: rgba(219, 240, 255, 0.85);
}

.ztg-service-hint {
  color: #7dd3fc;
}

.ztg-error {
  position: relative;
  display: flex;
  align-items: center;
  gap: 8px;
  margin: 0 0 16px;
  padding: 10px 12px;
  border-radius: 10px;
  background: rgba(185, 28, 28, 0.42);
  border: 1px solid rgba(252, 165, 165, 0.55);
  color: #fee2e2;
  font-size: 13px;
  line-height: 1.45;
}

.ztg-error-dot {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: #fca5a5;
  flex-shrink: 0;
}

.ztg-form {
  position: relative;
}

.ztg-input-group {
  display: flex;
  align-items: center;
  height: 44px;
  margin-bottom: 14px;
  border: 1px solid rgba(147, 197, 253, 0.48);
  border-radius: 11px;
  background: rgba(255, 255, 255, 0.94);
  box-shadow: inset 0 1px 2px rgba(15, 23, 42, 0.08);
  overflow: hidden;
  transition: border-color 0.22s ease, box-shadow 0.22s ease, background-color 0.22s ease;
}

.ztg-input-group:focus-within {
  border-color: #38bdf8;
  background: #ffffff;
  box-shadow:
    0 0 0 3px rgba(56, 189, 248, 0.28),
    0 6px 18px rgba(14, 165, 233, 0.16);
}

.ztg-icon-box {
  width: 42px;
  height: 100%;
  flex-shrink: 0;
  border-right: 1px solid rgba(59, 130, 246, 0.22);
  background-color: rgba(37, 99, 235, 0.08);
  background-size: 18px 18px;
  background-repeat: no-repeat;
  background-position: center;
}

.ztg-input-group input {
  flex: 1;
  min-width: 0;
  height: 100%;
  padding: 0 12px;
  border: none;
  outline: none;
  background: transparent;
  color: #0f172a;
  font-size: 14px;
}

.ztg-input-group input::placeholder {
  color: #94a3b8;
}

.ztg-input-action {
  border: none;
  background: transparent;
  color: #64748b;
  width: 34px;
  height: 100%;
  display: grid;
  place-items: center;
  cursor: pointer;
  font-size: 18px;
  line-height: 1;
  transition: color 0.18s;
}

.ztg-input-action:hover {
  color: #1d4ed8;
}

.ztg-captcha-row {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-bottom: 14px;
}

.ztg-captcha-input {
  flex: 1;
  margin-bottom: 0;
}

.ztg-captcha-img {
  width: 118px;
  height: 44px;
  border-radius: 10px;
  border: 1px solid rgba(147, 197, 253, 0.55);
  cursor: pointer;
  object-fit: cover;
  transition: transform 0.2s, border-color 0.2s;
}

.ztg-captcha-img:hover {
  transform: scale(1.02);
  border-color: #7dd3fc;
}

.ztg-remember-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin: 4px 0 18px;
  font-size: 13px;
}

.ztg-remember {
  display: inline-flex !important;
  flex-direction: row !important;
  align-items: center;
  gap: 7px;
  color: rgba(240, 249, 255, 0.95) !important;
  cursor: pointer;
}

.ztg-remember input[type='checkbox'] {
  accent-color: #38bdf8;
  width: 15px;
  height: 15px;
}

.ztg-sm2 {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-size: 12px;
  color: #86efac;
  padding: 2px 8px;
  border-radius: 999px;
  background: rgba(34, 197, 94, 0.14);
  border: 1px solid rgba(134, 239, 172, 0.35);
}

.ztg-sm2-dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: #4ade80;
  box-shadow: 0 0 8px #4ade80;
}

.ztg-submit {
  position: relative;
  width: 100%;
  height: 46px;
  border: 1px solid rgba(186, 230, 253, 0.5);
  border-radius: 11px;
  background: linear-gradient(135deg, #2563eb 0%, #3b82f6 50%, #0ea5e9 100%);
  color: #ffffff;
  font-size: 16px;
  font-weight: 600;
  letter-spacing: 0.08em;
  cursor: pointer;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  overflow: hidden;
  box-shadow:
    0 10px 26px rgba(37, 99, 235, 0.42),
    inset 0 1px 1px rgba(255, 255, 255, 0.35);
  transition: transform 0.22s ease, box-shadow 0.22s ease, filter 0.22s ease;
}

.ztg-submit::after {
  content: '';
  position: absolute;
  top: 0;
  left: -120%;
  width: 60%;
  height: 100%;
  background: linear-gradient(
    105deg,
    transparent 0%,
    rgba(255, 255, 255, 0.32) 50%,
    transparent 100%
  );
  transition: left 0.55s ease;
}

.ztg-submit:hover:not(:disabled) {
  transform: translateY(-1.5px);
  box-shadow:
    0 14px 32px rgba(14, 165, 233, 0.52),
    inset 0 1px 1px rgba(255, 255, 255, 0.45);
  filter: brightness(1.05);
}

.ztg-submit:hover:not(:disabled)::after {
  left: 140%;
}

.ztg-submit:active:not(:disabled) {
  transform: translateY(0);
}

.ztg-submit:disabled {
  opacity: 0.65;
  cursor: not-allowed;
}

.ztg-spinner {
  width: 16px;
  height: 16px;
  border-radius: 50%;
  border: 2px solid rgba(255, 255, 255, 0.35);
  border-top-color: #ffffff;
  animation: ztg-spin 0.75s linear infinite;
}

@keyframes ztg-spin {
  to {
    transform: rotate(360deg);
  }
}

.ztg-tips {
  position: relative;
  margin-top: 20px;
  padding: 12px 14px;
  border-radius: 12px;
  background: rgba(6, 26, 54, 0.36);
  border: 1px solid rgba(147, 197, 253, 0.2);
  color: #ffffff;
}

.ztg-tips-title {
  font-size: 12.5px;
  font-weight: 700;
  color: #bae6fd;
  margin-bottom: 5px;
}

.ztg-tips-body {
  font-size: 12px;
  line-height: 1.7;
  color: rgba(224, 242, 254, 0.86);
}

.ztg-footer {
  height: 76px;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 2px;
  font-size: 13.5px;
  color: rgba(255, 255, 255, 0.94);
  text-shadow: 0 1px 6px rgba(0, 0, 0, 0.65);
}

.ztg-fade-enter-active,
.ztg-fade-leave-active {
  transition: opacity 0.22s ease, transform 0.22s ease;
}
.ztg-fade-enter-from,
.ztg-fade-leave-to {
  opacity: 0;
  transform: translateY(-4px);
}

@media (max-width: 820px) {
  .ztg-header {
    padding: 0 16px;
  }
  .ztg-title {
    font-size: 20px;
  }
  .ztg-subtitle {
    display: none;
  }
  .ztg-content {
    justify-content: center;
    padding: 16px;
  }
  .ztg-box {
    padding: 24px 20px;
  }
}
</style>
