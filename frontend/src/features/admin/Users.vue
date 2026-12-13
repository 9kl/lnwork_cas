<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue';
import { useRoute } from 'vue-router';
import { ElMessage } from 'element-plus';
import { apiRequest, ApiError } from '../../api/client';
import type { AdminUser, PaginatedResult } from '../../api/types';
import { formatDateTime } from '../../utils/format';
import { confirmAction } from '../../components/confirm';
import AppDialog from '../../components/AppDialog.vue';
import ListPanel from '../../components/ListPanel.vue';
import PageHeader from '../../components/PageHeader.vue';
import PagePagination from '../../components/PagePagination.vue';
import StatusBadge from '../../components/StatusBadge.vue';
import TempPasswordDialog from '../../components/TempPasswordDialog.vue';

const route = useRoute();
const loading = ref(false);
const error = ref('');
const items = ref<AdminUser[]>([]);
const total = ref(0);
const page = ref(1);
const pageSize = ref(20);

const filters = reactive({
  keyword: '',
  status: '',
  securityFilter: String(route.query.security_filter || ''),
});

const editorOpen = ref(false);
const saving = ref(false);
const editingId = ref<string | null>(null);
const editorForm = reactive({
  username: '',
  display_name: '',
  phone: '',
  email: '',
  department: '',
  job_title: '',
  is_super_admin: false,
  status: 'active' as 'active' | 'disabled',
  password_never_expires: false,
  temp_password_ttl_hours: 24,
  remark: '',
});

const resetDialogOpen = ref(false);
const resetTarget = ref<AdminUser | null>(null);
const resetTtlHours = ref(24);
const resetting = ref(false);

const tempSecretDialog = reactive({
  open: false,
  title: '',
  username: '',
  secret: '',
  expiresAt: '' as string | null,
});

async function load() {
  loading.value = true;
  error.value = '';
  try {
    const qs = new URLSearchParams({
      page: String(page.value),
      page_size: String(pageSize.value),
      keyword: filters.keyword.trim(),
      status: filters.status,
      security_filter: filters.securityFilter,
    });
    const res = await apiRequest<PaginatedResult<AdminUser>>(`/api/admin/users?${qs.toString()}`);
    items.value = res.items;
    total.value = res.total;
  } catch (err) {
    error.value = err instanceof ApiError ? err.message : '加载用户列表失败';
  } finally {
    loading.value = false;
  }
}

function search() {
  page.value = 1;
  void load();
}

function resetFilters() {
  filters.keyword = '';
  filters.status = '';
  filters.securityFilter = '';
  page.value = 1;
  void load();
}

function openCreate() {
  editingId.value = null;
  Object.assign(editorForm, {
    username: '',
    display_name: '',
    phone: '',
    email: '',
    department: '',
    job_title: '',
    is_super_admin: false,
    status: 'active',
    password_never_expires: false,
    temp_password_ttl_hours: 24,
    remark: '',
  });
  editorOpen.value = true;
}

function openEdit(row: AdminUser) {
  editingId.value = row.id;
  Object.assign(editorForm, {
    username: row.username,
    display_name: row.display_name,
    phone: row.phone,
    email: row.email,
    department: row.department,
    job_title: row.job_title,
    is_super_admin: row.is_super_admin,
    status: row.status,
    password_never_expires: row.password_never_expires,
    temp_password_ttl_hours: 24,
    remark: row.remark,
  });
  editorOpen.value = true;
}

async function saveUser() {
  saving.value = true;
  try {
    if (!editingId.value) {
      const res = await apiRequest<{
        user: AdminUser;
        temp_password: string;
        temp_password_expires_at: string;
      }>('/api/admin/users', {
        method: 'POST',
        body: { ...editorForm },
      });
      editorOpen.value = false;
      tempSecretDialog.title = '用户创建成功 — 一次性动态临时密码';
      tempSecretDialog.username = `${res.user.display_name} (${res.user.username})`;
      tempSecretDialog.secret = res.temp_password;
      tempSecretDialog.expiresAt = res.temp_password_expires_at;
      tempSecretDialog.open = true;
    } else {
      await apiRequest(`/api/admin/users/${editingId.value}`, {
        method: 'PUT',
        body: {
          display_name: editorForm.display_name,
          phone: editorForm.phone,
          email: editorForm.email,
          department: editorForm.department,
          job_title: editorForm.job_title,
          is_super_admin: editorForm.is_super_admin,
          status: editorForm.status,
          password_never_expires: editorForm.password_never_expires,
          remark: editorForm.remark,
        },
      });
      editorOpen.value = false;
      ElMessage.success('用户信息已更新');
    }
    await load();
  } catch (err) {
    ElMessage.error(err instanceof ApiError ? err.message : '保存用户失败');
  } finally {
    saving.value = false;
  }
}

function openResetDialog(row: AdminUser) {
  resetTarget.value = row;
  resetTtlHours.value = 24;
  resetDialogOpen.value = true;
}

async function confirmResetPassword() {
  if (!resetTarget.value) return;
  resetting.value = true;
  try {
    const res = await apiRequest<{
      user: AdminUser;
      temp_password: string;
      temp_password_expires_at: string;
    }>(`/api/admin/users/${resetTarget.value.id}/reset-password`, {
      method: 'POST',
      body: { temp_password_ttl_hours: resetTtlHours.value },
    });
    resetDialogOpen.value = false;
    tempSecretDialog.title = '动态密码重置成功';
    tempSecretDialog.username = `${res.user.display_name} (${res.user.username})`;
    tempSecretDialog.secret = res.temp_password;
    tempSecretDialog.expiresAt = res.temp_password_expires_at;
    tempSecretDialog.open = true;
    await load();
  } catch (err) {
    ElMessage.error(err instanceof ApiError ? err.message : '重置密码失败');
  } finally {
    resetting.value = false;
  }
}

async function unlockUser(row: AdminUser) {
  try {
    await apiRequest(`/api/admin/users/${row.id}/unlock`, { method: 'POST' });
    ElMessage.success(`已解锁账号 ${row.username}`);
    await load();
  } catch (err) {
    ElMessage.error(err instanceof ApiError ? err.message : '解锁失败');
  }
}

async function forceChangePwd(row: AdminUser) {
  try {
    await confirmAction(
      `确认要求用户 ${row.username} 下次登录强制修改密码？其当前所有 SSO 会话将立即失效。`,
      '强制改密确认',
    );
    await apiRequest(`/api/admin/users/${row.id}/force-password-change`, { method: 'POST' });
    ElMessage.success('已设置强制改密并注销其在线会话');
    await load();
  } catch (err) {
    if (err instanceof ApiError) ElMessage.error(err.message);
  }
}

async function deleteUser(row: AdminUser) {
  try {
    await confirmAction(
      `确认永久删除账号 ${row.username}（${row.display_name}）？此操作不可恢复。`,
      '删除用户确认',
      { confirmButtonText: '删除用户', type: 'error' },
    );
    await apiRequest(`/api/admin/users/${row.id}`, { method: 'DELETE' });
    ElMessage.success('用户已删除');
    await load();
  } catch (err) {
    if (err instanceof ApiError) ElMessage.error(err.message);
  }
}

onMounted(load);
</script>

<template>
  <PageHeader
    title="用户管理"
    description="管理统一身份账号、一次性动态临时密码下发、密码有效期与锁定解锁"
  />

  <ListPanel title="统一身份用户" :error="error" @search="search">
    <template #actions>
      <el-button @click="load">刷新</el-button>
      <el-button type="primary" @click="openCreate">新增用户</el-button>
    </template>

    <template #filters>
      <div class="filter-item grow">
        <span class="filter-label">关键词</span>
        <el-input v-model="filters.keyword" clearable placeholder="账号 / 姓名 / 手机 / 部门" />
      </div>
      <div class="filter-item">
        <span class="filter-label">账号状态</span>
        <el-select v-model="filters.status" clearable placeholder="全部状态">
          <el-option label="正常启用" value="active" />
          <el-option label="已停用" value="disabled" />
        </el-select>
      </div>
      <div class="filter-item">
        <span class="filter-label">安全状态</span>
        <el-select v-model="filters.securityFilter" clearable placeholder="全部安全状态">
          <el-option label="已锁定" value="locked" />
          <el-option label="动态临时密码" value="temp_password" />
          <el-option label="待首次/强制改密" value="must_change" />
          <el-option label="密码已过期" value="password_expired" />
          <el-option label="密码即将到期" value="password_expiring" />
        </el-select>
      </div>
      <div class="actions">
        <el-button type="primary" native-type="submit">查询</el-button>
        <el-button @click="resetFilters">重置</el-button>
      </div>
    </template>

    <el-table :data="items" v-loading="loading" empty-text="暂无匹配的用户记录">
      <el-table-column label="序号" width="68" align="center">
        <template #default="{ $index }">
          <span class="mono muted">{{ (page - 1) * pageSize + $index + 1 }}</span>
        </template>
      </el-table-column>

      <el-table-column label="用户" min-width="180">
        <template #default="{ row }">
          <div class="table-name">
            <strong>
              {{ row.display_name }}
              <el-tag v-if="row.is_super_admin" size="small" type="primary" style="margin-left: 6px">
                超管
              </el-tag>
            </strong>
            <code>{{ row.username }}</code>
          </div>
        </template>
      </el-table-column>

      <el-table-column label="部门 / 联系" min-width="190">
        <template #default="{ row }">
          <div>{{ row.department || '—' }} <span v-if="row.job_title" class="muted">· {{ row.job_title }}</span></div>
          <small>{{ row.phone || row.email || '未登记联系方式' }}</small>
        </template>
      </el-table-column>

      <el-table-column label="账号状态" width="110">
        <template #default="{ row }">
          <StatusBadge :value="row.status" />
        </template>
      </el-table-column>

      <el-table-column label="密码与安全状态" min-width="230">
        <template #default="{ row }">
          <div class="actions" style="gap: 6px">
            <StatusBadge v-if="row.security.locked" value="locked" />
            <StatusBadge
              v-if="row.security.is_temp_password"
              :value="row.security.temp_password_expired ? 'expired' : 'temp_password'"
              :label="row.security.temp_password_expired ? '临时密码已失效' : '动态临时密码'"
            />
            <StatusBadge v-else-if="row.security.password_expired" value="expired" label="密码已过期" />
            <StatusBadge
              v-else-if="row.security.password_expiring_soon"
              value="expiring"
              :label="`${row.security.days_until_expiry}天后过期`"
            />
            <StatusBadge v-else-if="row.security.must_change_password" value="must_change" />
            <StatusBadge v-else value="active" label="密码正常" />
          </div>
          <small v-if="row.security.is_temp_password && row.security.temp_password_expires_at">
            临时密码截止：{{ formatDateTime(row.security.temp_password_expires_at) }}
          </small>
          <small v-else-if="row.security.password_expires_at">
            密码有效期至：{{ formatDateTime(row.security.password_expires_at) }}
          </small>
        </template>
      </el-table-column>

      <el-table-column label="最近登录" min-width="170">
        <template #default="{ row }">
          <div>{{ formatDateTime(row.last_login_at) }}</div>
          <small v-if="row.last_login_ip" class="mono">{{ row.last_login_ip }}</small>
        </template>
      </el-table-column>

      <el-table-column label="操作" width="270" fixed="right">
        <template #default="{ row }">
          <el-button link type="primary" @click="openEdit(row)">编辑</el-button>
          <el-button link type="primary" @click="openResetDialog(row)">动态重置密码</el-button>
          <el-button v-if="row.security.locked" link type="warning" @click="unlockUser(row)">解锁</el-button>
          <el-dropdown trigger="click">
            <el-button link>更多</el-button>
            <template #dropdown>
              <el-dropdown-menu>
                <el-dropdown-item @click="forceChangePwd(row)">强制下次改密</el-dropdown-item>
                <el-dropdown-item divided style="color: var(--cas-danger)" @click="deleteUser(row)">
                  删除账号
                </el-dropdown-item>
              </el-dropdown-menu>
            </template>
          </el-dropdown>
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

  <!-- Create / Edit User Dialog -->
  <AppDialog
    v-model="editorOpen"
    :title="editingId ? `编辑用户 · ${editorForm.username}` : '新增用户（自动生成动态临时密码）'"
    size="medium"
    :busy="saving"
  >
    <el-form label-position="top" class="form-grid">
      <el-form-item label="登录账号" required>
        <el-input
          v-model="editorForm.username"
          :disabled="Boolean(editingId)"
          placeholder="字母、数字、下划线或点号，不区分大小写"
        />
      </el-form-item>
      <el-form-item label="姓名" required>
        <el-input v-model="editorForm.display_name" placeholder="请输入真实姓名" />
      </el-form-item>
      <el-form-item label="手机号">
        <el-input v-model="editorForm.phone" placeholder="选填" />
      </el-form-item>
      <el-form-item label="电子邮箱">
        <el-input v-model="editorForm.email" placeholder="选填" />
      </el-form-item>
      <el-form-item label="所属部门">
        <el-input v-model="editorForm.department" placeholder="选填" />
      </el-form-item>
      <el-form-item label="岗位职务">
        <el-input v-model="editorForm.job_title" placeholder="选填" />
      </el-form-item>

      <el-form-item v-if="!editingId" label="动态临时密码有效期（小时）">
        <el-input-number v-model="editorForm.temp_password_ttl_hours" :min="1" :max="168" />
        <small>系统将自动生成 12 位高强度一次性随机密码，用户首次登录须强制修改。</small>
      </el-form-item>
      <el-form-item v-else label="账号状态">
        <el-select v-model="editorForm.status">
          <el-option label="正常启用" value="active" />
          <el-option label="已停用（立即注销在线会话）" value="disabled" />
        </el-select>
      </el-form-item>

      <el-form-item label="角色与密码策略">
        <div class="actions">
          <el-checkbox v-model="editorForm.is_super_admin">超级管理员</el-checkbox>
          <el-checkbox v-model="editorForm.password_never_expires">密码永不过期（服务账号）</el-checkbox>
        </div>
      </el-form-item>

      <el-form-item label="备注" class="full">
        <el-input v-model="editorForm.remark" type="textarea" :rows="2" placeholder="可选备注说明" />
      </el-form-item>
    </el-form>

    <template #footer="{ close }">
      <el-button :disabled="saving" @click="close">取消</el-button>
      <el-button type="primary" :loading="saving" @click="saveUser">
        {{ editingId ? '保存修改' : '创建并生成动态密码' }}
      </el-button>
    </template>
  </AppDialog>

  <!-- Reset Dynamic Password Dialog -->
  <AppDialog
    v-model="resetDialogOpen"
    :title="`动态重置密码 · ${resetTarget?.username || ''}`"
    size="small"
    :busy="resetting"
  >
    <p class="muted" style="margin-top: 0">
      重置后系统将生成全新的一次性高强度随机动态密码，同时解除账号锁定并注销该用户当前所有 SSO 会话；用户须在有效期内登录并立即设置新密码。
    </p>
    <el-form label-position="top">
      <el-form-item label="本次动态临时密码有效期（小时，1–168）">
        <el-input-number v-model="resetTtlHours" :min="1" :max="168" />
      </el-form-item>
    </el-form>
    <template #footer="{ close }">
      <el-button :disabled="resetting" @click="close">取消</el-button>
      <el-button type="primary" :loading="resetting" @click="confirmResetPassword">
        生成动态密码
      </el-button>
    </template>
  </AppDialog>

  <!-- One-time Dynamic Password Display Dialog -->
  <TempPasswordDialog
    v-model="tempSecretDialog.open"
    :title="tempSecretDialog.title"
    label="一次性动态临时密码"
    :username="tempSecretDialog.username"
    :secret="tempSecretDialog.secret"
    :expires-at="tempSecretDialog.expiresAt"
  />
</template>
