<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue';
import { apiRequest, ApiError } from '../../api/client';
import type { AuditLogItem, PaginatedResult } from '../../api/types';
import { formatDateTime } from '../../utils/format';
import AppDialog from '../../components/AppDialog.vue';
import ListPanel from '../../components/ListPanel.vue';
import PageHeader from '../../components/PageHeader.vue';
import PagePagination from '../../components/PagePagination.vue';
import StatusBadge from '../../components/StatusBadge.vue';

const loading = ref(false);
const error = ref('');
const items = ref<AuditLogItem[]>([]);
const total = ref(0);
const page = ref(1);
const pageSize = ref(20);

const filters = reactive({
  keyword: '',
  action: '',
  status: '',
});

const detailOpen = ref(false);
const detailRow = ref<AuditLogItem | null>(null);

const actionOptions = [
  { value: 'auth.login', label: '用户登录' },
  { value: 'auth.account_locked', label: '账号锁定' },
  { value: 'security.rate_limited', label: '触发频率限流' },
  { value: 'auth.change_password', label: '修改密码' },
  { value: 'auth.logout', label: '退出登录' },
  { value: 'cas.ticket_issue', label: '签发 CAS 票据' },
  { value: 'cas.ticket_validate', label: '校验 CAS 票据' },
  { value: 'user.create', label: '新增用户' },
  { value: 'user.reset_password', label: '重置动态密码' },
  { value: 'user.unlock', label: '解锁用户' },
  { value: 'subsystem.create', label: '注册子系统' },
  { value: 'subsystem.rotate_secret', label: '轮换子系统密钥' },
  { value: 'settings.update', label: '修改安全策略' },
];

async function load() {
  loading.value = true;
  error.value = '';
  try {
    const qs = new URLSearchParams({
      page: String(page.value),
      page_size: String(pageSize.value),
      keyword: filters.keyword.trim(),
      action: filters.action,
      status: filters.status,
    });
    const res = await apiRequest<PaginatedResult<AuditLogItem>>(
      `/api/admin/audit-logs?${qs.toString()}`,
    );
    items.value = res.items;
    total.value = res.total;
  } catch (err) {
    error.value = err instanceof ApiError ? err.message : '加载审计日志失败';
  } finally {
    loading.value = false;
  }
}

function viewDetail(row: AuditLogItem) {
  detailRow.value = row;
  detailOpen.value = true;
}

onMounted(load);
</script>

<template>
  <PageHeader title="安全审计日志" description="全程留痕登录认证、票据签发校验、动态密码重置、锁定解锁及后台管理操作" />

  <ListPanel title="审计事件记录" :error="error" @search="page = 1; load()">
    <template #actions>
      <el-button @click="load">刷新</el-button>
    </template>

    <template #filters>
      <div class="filter-item grow">
        <span class="filter-label">关键词</span>
        <el-input v-model="filters.keyword" clearable placeholder="操作人 / IP / 目标对象 / 详情" />
      </div>
      <div class="filter-item">
        <span class="filter-label">事件类型</span>
        <el-select v-model="filters.action" clearable placeholder="全部事件">
          <el-option v-for="opt in actionOptions" :key="opt.value" :label="opt.label" :value="opt.value" />
        </el-select>
      </div>
      <div class="filter-item">
        <span class="filter-label">结果</span>
        <el-select v-model="filters.status" clearable placeholder="全部结果">
          <el-option label="成功" value="success" />
          <el-option label="失败" value="failure" />
        </el-select>
      </div>
      <div class="actions">
        <el-button type="primary" native-type="submit">查询</el-button>
      </div>
    </template>

    <el-table :data="items" v-loading="loading" empty-text="暂无审计日志记录">
      <el-table-column label="序号" width="68" align="center">
        <template #default="{ $index }">
          <span class="mono muted">{{ (page - 1) * pageSize + $index + 1 }}</span>
        </template>
      </el-table-column>
      <el-table-column label="时间" width="175">
        <template #default="{ row }">{{ formatDateTime(row.created_at) }}</template>
      </el-table-column>
      <el-table-column prop="actor_username" label="操作账号" width="130" />
      <el-table-column label="事件" width="200">
        <template #default="{ row }"><code>{{ row.action }}</code></template>
      </el-table-column>
      <el-table-column label="结果" width="90">
        <template #default="{ row }"><StatusBadge :value="row.status" /></template>
      </el-table-column>
      <el-table-column label="客户端 IP" width="140">
        <template #default="{ row }"><code class="mono">{{ row.client_ip || '—' }}</code></template>
      </el-table-column>
      <el-table-column label="目标对象" min-width="180">
        <template #default="{ row }">
          <span v-if="row.target_type">{{ row.target_type }}: </span>
          <code>{{ row.target_id || '—' }}</code>
        </template>
      </el-table-column>
      <el-table-column label="详情" width="120" fixed="right">
        <template #default="{ row }">
          <el-button link type="primary" @click="viewDetail(row)">查看证据</el-button>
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

  <AppDialog
    v-model="detailOpen"
    :title="`审计详情 #${detailRow?.id || ''}`"
    size="medium"
    intent="info"
  >
    <pre
      v-if="detailRow"
      style="background: var(--cas-surface-alt); padding: 16px; border-radius: 8px; overflow: auto"
    >{{ JSON.stringify(detailRow, null, 2) }}</pre>
  </AppDialog>
</template>
