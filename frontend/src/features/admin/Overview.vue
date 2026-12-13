<script setup lang="ts">
import { onMounted, ref } from 'vue';
import { useRouter } from 'vue-router';
import { apiRequest, ApiError } from '../../api/client';
import AsyncError from '../../components/AsyncError.vue';
import PageHeader from '../../components/PageHeader.vue';
import StatusBadge from '../../components/StatusBadge.vue';

interface OverviewData {
  users: {
    total: number;
    active: number;
    disabled: number;
    locked: number;
    temp_password: number;
    password_expired: number;
    password_expiring_soon: number;
  };
  subsystems: {
    total: number;
    active: number;
    expired: number;
    disabled: number;
  };
  sessions: { active: number };
  auth_24h: { success: number; failure: number };
  background: {
    jobs: Array<{
      name: string;
      label: string;
      interval: number;
      state: string;
      total_runs: number;
      last_duration_ms: number | null;
      last_error: string;
    }>;
  };
}

const router = useRouter();
const loading = ref(false);
const error = ref('');
const data = ref<OverviewData | null>(null);

async function load() {
  loading.value = true;
  error.value = '';
  try {
    data.value = await apiRequest<OverviewData>('/api/admin/overview');
  } catch (err) {
    error.value = err instanceof ApiError ? err.message : '加载总览数据失败';
  } finally {
    loading.value = false;
  }
}

onMounted(load);
</script>

<template>
  <PageHeader title="安全总览" description="实时监控身份目录、密码生命周期风险、接入系统与 SSO 会话状态">
    <el-button :loading="loading" @click="load">刷新</el-button>
  </PageHeader>

  <AsyncError v-if="error" :message="error" style="margin-bottom: 16px" />

  <div class="stats-grid" v-loading="loading">
    <div class="stat-card">
      <div class="stat-label">用户总数</div>
      <div class="stat-value">{{ data?.users.total ?? 0 }}</div>
      <div class="stat-sub">
        启用 {{ data?.users.active ?? 0 }} · 停用 {{ data?.users.disabled ?? 0 }}
      </div>
    </div>

    <div class="stat-card">
      <div class="stat-label">活跃 SSO 会话</div>
      <div class="stat-value" style="color: var(--cas-link)">{{ data?.sessions.active ?? 0 }}</div>
      <div class="stat-sub">近 24h 登录成功 {{ data?.auth_24h.success ?? 0 }} 次</div>
    </div>

    <div class="stat-card">
      <div class="stat-label">接入子系统</div>
      <div class="stat-value" style="color: var(--cas-success)">{{ data?.subsystems.active ?? 0 }}</div>
      <div class="stat-sub">
        共 {{ data?.subsystems.total ?? 0 }} 个 · 到期 {{ data?.subsystems.expired ?? 0 }} · 停用
        {{ data?.subsystems.disabled ?? 0 }}
      </div>
    </div>

    <div class="stat-card">
      <div class="stat-label">安全待关注账号</div>
      <div
        class="stat-value"
        :style="{
          color:
            (data?.users.locked || 0) + (data?.users.password_expired || 0) > 0
              ? 'var(--cas-danger)'
              : 'var(--cas-warning)',
        }"
      >
        {{
          (data?.users.locked || 0) +
          (data?.users.password_expired || 0) +
          (data?.users.temp_password || 0)
        }}
      </div>
      <div class="stat-sub">近 24h 认证失败 {{ data?.auth_24h.failure ?? 0 }} 次</div>
    </div>
  </div>

  <div class="panel">
    <h2>密码与账号安全告警</h2>
    <div class="alert-grid">
      <div class="risk-item" @click="router.push('/admin/users?security_filter=locked')">
        <span class="risk-title">已锁定账号</span>
        <strong class="risk-num danger">{{ data?.users.locked ?? 0 }}</strong>
        <small>连续输错密码触发锁定，可前往解锁</small>
      </div>
      <div class="risk-item" @click="router.push('/admin/users?security_filter=temp_password')">
        <span class="risk-title">动态临时密码待激活</span>
        <strong class="risk-num warn">{{ data?.users.temp_password ?? 0 }}</strong>
        <small>新建或重置后的临时密码，须在有效期内登录改密</small>
      </div>
      <div class="risk-item" @click="router.push('/admin/users?security_filter=password_expired')">
        <span class="risk-title">密码已过期</span>
        <strong class="risk-num danger">{{ data?.users.password_expired ?? 0 }}</strong>
        <small>下次登录将被强制要求修改密码</small>
      </div>
      <div class="risk-item" @click="router.push('/admin/users?security_filter=password_expiring')">
        <span class="risk-title">密码即将到期</span>
        <strong class="risk-num warn">{{ data?.users.password_expiring_soon ?? 0 }}</strong>
        <small>已进入临期提醒窗口，门户将展示提醒横幅</small>
      </div>
    </div>
  </div>

  <div class="panel">
    <h2>CAS 3.0 协议端点与后台任务</h2>
    <div class="endpoint-list">
      <div><span class="muted">统一登录入口</span><code>GET /cas/login?service=&lt;callback&gt;</code></div>
      <div><span class="muted">CAS 3.0 票据校验</span><code>GET /cas/p3/serviceValidate?service=&lt;callback&gt;&amp;ticket=ST-...[&amp;format=JSON]</code></div>
      <div><span class="muted">CAS 2.0 票据校验</span><code>GET /cas/serviceValidate?service=&lt;callback&gt;&amp;ticket=ST-...</code></div>
      <div><span class="muted">统一登出 (SLO)</span><code>GET /cas/logout[?service=&lt;callback&gt;]</code></div>
      <div><span class="muted">子系统授权校验</span><code>POST /cas/authorized</code></div>
    </div>

    <el-table
      v-if="data?.background.jobs.length"
      :data="data.background.jobs"
      style="margin-top: 20px"
    >
      <el-table-column prop="label" label="后台任务" min-width="200" />
      <el-table-column label="状态" width="120">
        <template #default="{ row }"><StatusBadge :value="row.state" /></template>
      </el-table-column>
      <el-table-column prop="interval" label="周期（秒）" width="110" />
      <el-table-column prop="total_runs" label="累计执行" width="110" />
      <el-table-column label="最近耗时" width="120">
        <template #default="{ row }">
          {{ row.last_duration_ms != null ? `${row.last_duration_ms} ms` : '—' }}
        </template>
      </el-table-column>
    </el-table>
  </div>
</template>

<style scoped>
.alert-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 14px;
}

.risk-item {
  background: var(--cas-surface-alt);
  border: 1px solid var(--cas-border);
  border-radius: 8px;
  padding: 16px;
  cursor: pointer;
  display: grid;
  gap: 6px;
  transition: border-color 0.2s;
}

.risk-item:hover {
  border-color: #3b82f6;
}

.risk-title {
  font-size: 13px;
  color: var(--cas-muted);
}

.risk-num {
  font-size: 26px;
  font-variant-numeric: tabular-nums;
}

.risk-num.danger {
  color: var(--cas-danger);
}

.risk-num.warn {
  color: var(--cas-warning);
}

.endpoint-list {
  display: grid;
  gap: 10px;
}

.endpoint-list > div {
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  gap: 12px;
  padding: 10px 14px;
  background: var(--cas-surface-alt);
  border-radius: 6px;
}

@media (max-width: 1100px) {
  .alert-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

@media (max-width: 640px) {
  .alert-grid {
    grid-template-columns: 1fr;
  }
}
</style>
