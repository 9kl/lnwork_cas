<script setup lang="ts">
import { onMounted, ref } from 'vue';
import { ElMessage } from 'element-plus';
import { CopyDocument } from '@element-plus/icons-vue';
import { apiRequest, ApiError } from '../../api/client';
import type { ActiveSession, PaginatedResult } from '../../api/types';
import { copyToClipboard, formatDateTime } from '../../utils/format';
import { confirmAction } from '../../components/confirm';
import ListPanel from '../../components/ListPanel.vue';
import PageHeader from '../../components/PageHeader.vue';
import PagePagination from '../../components/PagePagination.vue';
import StatusBadge from '../../components/StatusBadge.vue';

const loading = ref(false);
const error = ref('');
const keyword = ref('');
const statusFilter = ref<'active' | 'all' | 'expired' | 'revoked'>('active');
const items = ref<ActiveSession[]>([]);
const total = ref(0);
const page = ref(1);
const pageSize = ref(20);

function formatRemaining(seconds: number): string {
  if (seconds <= 0) return '已到期';
  const days = Math.floor(seconds / 86400);
  const hours = Math.floor((seconds % 86400) / 3600);
  const mins = Math.floor((seconds % 3600) / 60);
  if (days > 0) return `剩余 ${days} 天 ${hours} 小时`;
  if (hours > 0) return `剩余 ${hours} 小时 ${mins} 分钟`;
  return `剩余 ${Math.max(1, mins)} 分钟`;
}

async function copySessionId(id: string) {
  const ok = await copyToClipboard(id);
  if (ok) ElMessage.success('会话 ID 已复制');
  else ElMessage.warning('复制失败，请手动选中复制');
}

async function load() {
  loading.value = true;
  error.value = '';
  try {
    const qs = new URLSearchParams({
      page: String(page.value),
      page_size: String(pageSize.value),
      keyword: keyword.value.trim(),
      status: statusFilter.value,
    });
    const res = await apiRequest<PaginatedResult<ActiveSession>>(
      `/api/admin/sessions?${qs.toString()}`,
    );
    items.value = res.items;
    total.value = res.total;
  } catch (err) {
    error.value = err instanceof ApiError ? err.message : '加载会话列表失败';
  } finally {
    loading.value = false;
  }
}

function search() {
  page.value = 1;
  void load();
}

function resetFilters() {
  keyword.value = '';
  statusFilter.value = 'active';
  page.value = 1;
  void load();
}

async function revoke(row: ActiveSession) {
  try {
    const extra = row.is_current ? '（这是您当前正在使用的会话，操作后将立即退出登录）' : '';
    await confirmAction(
      `确认强制下线用户 ${row.username}（会话 ${row.id}，IP: ${row.client_ip}）？已接入并开启 SLO 的子系统将同步登出。${extra}`,
      '强制下线确认',
      { confirmButtonText: '强制下线', type: 'warning' },
    );
    await apiRequest(`/api/admin/sessions/${row.id}`, { method: 'DELETE' });
    ElMessage.success('会话已注销');
    await load();
  } catch (err) {
    if (err instanceof ApiError) ElMessage.error(err.message);
  }
}

onMounted(load);
</script>

<template>
  <PageHeader
    title="活跃 SSO 会话"
    description="查看全网统一认证会话（支持按会话 ID 检索与查看历史过期/注销会话），一键强制下线并触发 CAS 3.0 单点登出"
  />

  <ListPanel title="会话列表" :error="error" @search="search">
    <template #actions>
      <el-button @click="load">刷新</el-button>
    </template>

    <template #filters>
      <div class="filter-item grow">
        <span class="filter-label">关键词</span>
        <el-input v-model="keyword" clearable placeholder="会话 ID / 账号 / 姓名 / 客户端 IP" />
      </div>
      <div class="filter-item">
        <span class="filter-label">会话状态</span>
        <el-select v-model="statusFilter" @change="search">
          <el-option label="仅在线有效" value="active" />
          <el-option label="全部会话" value="all" />
          <el-option label="已过期" value="expired" />
          <el-option label="已注销" value="revoked" />
        </el-select>
      </div>
      <div class="actions">
        <el-button type="primary" native-type="submit">查询</el-button>
        <el-button @click="resetFilters">重置</el-button>
      </div>
    </template>

    <el-table :data="items" v-loading="loading" empty-text="暂无匹配的 SSO 会话">
      <el-table-column label="序号" width="68" align="center">
        <template #default="{ $index }">
          <span class="mono muted">{{ (page - 1) * pageSize + $index + 1 }}</span>
        </template>
      </el-table-column>

      <el-table-column label="会话 ID" min-width="260">
        <template #default="{ row }">
          <div style="display: flex; align-items: center; gap: 6px">
            <code class="mono" style="font-size: 12px">{{ row.id }}</code>
            <el-button
              link
              type="primary"
              title="复制会话 ID"
              aria-label="复制会话 ID"
              @click="copySessionId(row.id)"
            >
              <el-icon><CopyDocument /></el-icon>
            </el-button>
          </div>
          <div class="actions" style="gap: 6px; margin-top: 4px">
            <el-tag v-if="row.is_current" size="small" type="primary">当前会话</el-tag>
            <el-tag v-if="row.remember_me" size="small" type="info">保持登录</el-tag>
          </div>
        </template>
      </el-table-column>

      <el-table-column label="用户" min-width="150">
        <template #default="{ row }">
          <div class="table-name">
            <strong>{{ row.display_name }}</strong>
            <code>{{ row.username }}</code>
          </div>
        </template>
      </el-table-column>

      <el-table-column label="状态" width="95">
        <template #default="{ row }">
          <StatusBadge :value="row.state" :label="row.state === 'active' ? '在线' : undefined" />
        </template>
      </el-table-column>

      <el-table-column label="客户端 IP" width="135">
        <template #default="{ row }"><code class="mono">{{ row.client_ip || '—' }}</code></template>
      </el-table-column>

      <el-table-column label="接入服务" width="95">
        <template #default="{ row }">{{ row.service_count }} 个</template>
      </el-table-column>

      <el-table-column label="登录时间 / 最近活跃" min-width="195">
        <template #default="{ row }">
          <div>{{ formatDateTime(row.created_at) }}</div>
          <small>活跃：{{ formatDateTime(row.last_seen_at) }}</small>
        </template>
      </el-table-column>

      <el-table-column label="过期时间 / 失效信息" min-width="200">
        <template #default="{ row }">
          <div>{{ formatDateTime(row.expires_at) }}</div>
          <small v-if="row.state === 'active'" style="color: var(--cas-success)">
            {{ formatRemaining(row.remaining_seconds) }}
          </small>
          <small v-else-if="row.state === 'revoked' && row.revoked_at" style="color: var(--cas-muted)">
            注销于：{{ formatDateTime(row.revoked_at) }}
          </small>
          <small v-else style="color: var(--cas-danger)">已过有效期</small>
        </template>
      </el-table-column>

      <el-table-column label="操作" width="120" fixed="right">
        <template #default="{ row }">
          <el-button v-if="row.state === 'active'" link type="danger" @click="revoke(row)">
            强制下线
          </el-button>
          <span v-else class="muted">—</span>
        </template>
      </el-table-column>
    </el-table>

    <template #pagination>
      <PagePagination
        v-model:page="page"
        v-model:page-size="pageSize"
        :total="total"
        :disabled="loading"
        @change="load"
      />
    </template>
  </ListPanel>
</template>
