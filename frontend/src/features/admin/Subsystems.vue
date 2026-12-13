<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue';
import { ElMessage } from 'element-plus';
import { apiRequest, ApiError } from '../../api/client';
import type { AdminShortcut, AdminSubsystem } from '../../api/types';
import { formatDate } from '../../utils/format';
import { confirmAction } from '../../components/confirm';
import AppDialog from '../../components/AppDialog.vue';
import AppDrawer from '../../components/AppDrawer.vue';
import AssetPicker from '../../components/AssetPicker.vue';
import ListPanel from '../../components/ListPanel.vue';
import PageHeader from '../../components/PageHeader.vue';
import StatusBadge from '../../components/StatusBadge.vue';
import TempPasswordDialog from '../../components/TempPasswordDialog.vue';

const loading = ref(false);
const error = ref('');
const items = ref<AdminSubsystem[]>([]);
const keyword = ref('');
const statusFilter = ref('');

const dialogOpen = ref(false);
const saving = ref(false);
const editingId = ref<string | null>(null);
const form = reactive({
  app_code: '',
  name: '',
  description: '',
  icon_url: '',
  cas_callback_url: '',
  cas_login_url: '',
  slo_enabled: false,
  slo_url: '',
  expires_at: '',
  show_home: true,
  sort_order: 100,
  status: 'active' as 'active' | 'disabled',
});

const secretDialog = reactive({
  open: false,
  title: '',
  username: '',
  secret: '',
});

// Shortcuts drawer state
const shortcutDrawerOpen = ref(false);
const shortcutSub = ref<AdminSubsystem | null>(null);
const shortcuts = ref<AdminShortcut[]>([]);
const loadingShortcuts = ref(false);
const scFormOpen = ref(false);
const scEditingId = ref<string | null>(null);
const scSaving = ref(false);
const scForm = reactive({
  name: '',
  target_url: '',
  icon_url: '',
  sort_order: 100,
  status: 'active' as 'active' | 'disabled',
  remark: '',
});

async function load() {
  loading.value = true;
  error.value = '';
  try {
    const qs = new URLSearchParams({ keyword: keyword.value.trim(), status: statusFilter.value });
    const res = await apiRequest<{ items: AdminSubsystem[] }>(`/api/admin/subsystems?${qs.toString()}`);
    items.value = res.items;
  } catch (err) {
    error.value = err instanceof ApiError ? err.message : '加载子系统列表失败';
  } finally {
    loading.value = false;
  }
}

function openCreate() {
  editingId.value = null;
  Object.assign(form, {
    app_code: '',
    name: '',
    description: '',
    icon_url: '',
    cas_callback_url: '',
    cas_login_url: '',
    slo_enabled: false,
    slo_url: '',
    expires_at: '',
    show_home: true,
    sort_order: 100,
    status: 'active',
  });
  dialogOpen.value = true;
}

function openEdit(row: AdminSubsystem) {
  editingId.value = row.id;
  Object.assign(form, {
    app_code: row.app_code,
    name: row.name,
    description: row.description,
    icon_url: row.icon_url,
    cas_callback_url: row.cas_callback_url,
    cas_login_url: row.cas_login_url,
    slo_enabled: row.slo_enabled,
    slo_url: row.slo_url,
    expires_at: row.expires_at ? row.expires_at.slice(0, 10) : '',
    show_home: row.show_home,
    sort_order: row.sort_order,
    status: row.status,
  });
  dialogOpen.value = true;
}

async function saveSubsystem() {
  saving.value = true;
  try {
    const body = { ...form, expires_at: form.expires_at || null };
    if (!editingId.value) {
      const res = await apiRequest<{ subsystem: AdminSubsystem; app_secret: string }>(
        '/api/admin/subsystems',
        { method: 'POST', body },
      );
      dialogOpen.value = false;
      secretDialog.title = '子系统注册成功 — App Secret';
      secretDialog.username = `${res.subsystem.name} (${res.subsystem.app_code})`;
      secretDialog.secret = res.app_secret;
      secretDialog.open = true;
    } else {
      await apiRequest(`/api/admin/subsystems/${editingId.value}`, { method: 'PUT', body });
      dialogOpen.value = false;
      ElMessage.success('子系统配置已更新');
    }
    await load();
  } catch (err) {
    ElMessage.error(err instanceof ApiError ? err.message : '保存子系统失败');
  } finally {
    saving.value = false;
  }
}

async function rotateSecret(row: AdminSubsystem) {
  try {
    await confirmAction(
      `确认轮换子系统 ${row.name}（${row.app_code}）的 App Secret？旧密钥将立即失效。`,
      '轮换密钥确认',
    );
    const res = await apiRequest<{ app_code: string; app_secret: string }>(
      `/api/admin/subsystems/${row.id}/rotate-secret`,
      { method: 'POST' },
    );
    secretDialog.title = 'App Secret 已轮换';
    secretDialog.username = `${row.name} (${res.app_code})`;
    secretDialog.secret = res.app_secret;
    secretDialog.open = true;
    await load();
  } catch (err) {
    if (err instanceof ApiError) ElMessage.error(err.message);
  }
}

async function deleteSubsystem(row: AdminSubsystem) {
  try {
    await confirmAction(
      `确认删除接入子系统 ${row.name}（${row.app_code}）及其快捷菜单？删除后该系统将无法再通过 CAS 登录。`,
      '删除子系统确认',
      { confirmButtonText: '删除子系统', type: 'error' },
    );
    await apiRequest(`/api/admin/subsystems/${row.id}`, { method: 'DELETE' });
    ElMessage.success('子系统已删除');
    await load();
  } catch (err) {
    if (err instanceof ApiError) ElMessage.error(err.message);
  }
}

async function openShortcuts(row: AdminSubsystem) {
  shortcutSub.value = row;
  shortcutDrawerOpen.value = true;
  await loadShortcuts();
}

async function loadShortcuts() {
  if (!shortcutSub.value) return;
  loadingShortcuts.value = true;
  try {
    const res = await apiRequest<{ items: AdminShortcut[] }>(
      `/api/admin/shortcuts?subsystem_id=${encodeURIComponent(shortcutSub.value.id)}`,
    );
    shortcuts.value = res.items;
  } finally {
    loadingShortcuts.value = false;
  }
}

function openCreateShortcut() {
  scEditingId.value = null;
  Object.assign(scForm, {
    name: '',
    target_url: '',
    icon_url: '',
    sort_order: 100,
    status: 'active',
    remark: '',
  });
  scFormOpen.value = true;
}

function openEditShortcut(sc: AdminShortcut) {
  scEditingId.value = sc.id;
  Object.assign(scForm, {
    name: sc.name,
    target_url: sc.target_url,
    icon_url: sc.icon_url,
    sort_order: sc.sort_order,
    status: sc.status,
    remark: sc.remark,
  });
  scFormOpen.value = true;
}

async function saveShortcut() {
  if (!shortcutSub.value) return;
  scSaving.value = true;
  try {
    if (!scEditingId.value) {
      await apiRequest('/api/admin/shortcuts', {
        method: 'POST',
        body: { ...scForm, subsystem_id: shortcutSub.value.id },
      });
    } else {
      await apiRequest(`/api/admin/shortcuts/${scEditingId.value}`, {
        method: 'PUT',
        body: { ...scForm },
      });
    }
    scFormOpen.value = false;
    ElMessage.success('快捷菜单已保存');
    await loadShortcuts();
    await load();
  } catch (err) {
    ElMessage.error(err instanceof ApiError ? err.message : '保存快捷菜单失败');
  } finally {
    scSaving.value = false;
  }
}

async function deleteShortcut(sc: AdminShortcut) {
  try {
    await confirmAction(`确认删除快捷菜单「${sc.name}」？`, '删除确认', { type: 'error' });
    await apiRequest(`/api/admin/shortcuts/${sc.id}`, { method: 'DELETE' });
    ElMessage.success('快捷菜单已删除');
    await loadShortcuts();
    await load();
  } catch (err) {
    if (err instanceof ApiError) ElMessage.error(err.message);
  }
}

onMounted(load);
</script>

<template>
  <PageHeader
    title="接入子系统管理"
    description="维护 CAS 3.0 业务系统白名单、单点登出 (SLO) 回调、App Secret 授权及门户快捷入口"
  />

  <ListPanel title="已注册子系统" :error="error" @search="load">
    <template #actions>
      <el-button @click="load">刷新</el-button>
      <el-button type="primary" @click="openCreate">新增子系统</el-button>
    </template>

    <template #filters>
      <div class="filter-item grow">
        <span class="filter-label">关键词</span>
        <el-input v-model="keyword" clearable placeholder="子系统名称 / App Code / 回调地址" />
      </div>
      <div class="filter-item">
        <span class="filter-label">状态</span>
        <el-select v-model="statusFilter" clearable placeholder="全部状态">
          <el-option label="正常启用" value="active" />
          <el-option label="已停用" value="disabled" />
        </el-select>
      </div>
      <div class="actions">
        <el-button type="primary" native-type="submit">查询</el-button>
      </div>
    </template>

    <el-table :data="items" v-loading="loading" empty-text="尚未注册接入业务系统">
      <el-table-column label="序号" width="68" align="center">
        <template #default="{ $index }">
          <span class="mono muted">{{ $index + 1 }}</span>
        </template>
      </el-table-column>

      <el-table-column label="子系统" min-width="200">
        <template #default="{ row }">
          <div style="display: flex; align-items: center; gap: 10px">
            <img
              v-if="row.icon_resolved_url || row.icon_url"
              :src="row.icon_resolved_url || row.icon_url"
              :alt="row.name"
              style="width: 30px; height: 30px; border-radius: 6px; object-fit: cover; flex-shrink: 0"
            />
            <div class="table-name">
              <strong>{{ row.name }}</strong>
              <code>{{ row.app_code }}</code>
            </div>
          </div>
        </template>
      </el-table-column>

      <el-table-column label="CAS 回调白名单 / SLO" min-width="260">
        <template #default="{ row }">
          <code style="font-size: 12px">{{ row.cas_callback_url }}</code>
          <small v-if="row.slo_enabled">SLO: {{ row.slo_url }}</small>
          <small v-else>未启用单点登出 (SLO)</small>
        </template>
      </el-table-column>

      <el-table-column label="授权状态" width="150">
        <template #default="{ row }">
          <StatusBadge :value="row.auth_state" />
          <small style="margin-top: 4px">到期：{{ formatDate(row.expires_at) }}</small>
        </template>
      </el-table-column>

      <el-table-column label="门户 / 快捷" width="120">
        <template #default="{ row }">
          <div>{{ row.show_home ? '门户可见' : '隐藏' }}</div>
          <small>{{ row.shortcut_count }} 个快捷入口</small>
        </template>
      </el-table-column>

      <el-table-column label="操作" width="280" fixed="right">
        <template #default="{ row }">
          <el-button link type="primary" @click="openEdit(row)">编辑</el-button>
          <el-button link type="primary" @click="openShortcuts(row)">快捷菜单</el-button>
          <el-button link type="primary" @click="rotateSecret(row)">轮换密钥</el-button>
          <el-button link type="danger" @click="deleteSubsystem(row)">删除</el-button>
        </template>
      </el-table-column>
    </el-table>
  </ListPanel>

  <AppDialog
    v-model="dialogOpen"
    :title="editingId ? `编辑子系统 · ${form.app_code}` : '新增接入子系统'"
    size="medium"
    :busy="saving"
  >
    <el-form label-position="top" class="form-grid">
      <el-form-item label="应用标识 (app_code)" required>
        <el-input
          v-model="form.app_code"
          :disabled="Boolean(editingId)"
          placeholder="如 erp-web、scada-cloud"
        />
      </el-form-item>
      <el-form-item label="子系统名称" required>
        <el-input v-model="form.name" placeholder="业务系统显示名称" />
      </el-form-item>
      <el-form-item label="CAS 回调白名单 URL" required class="full">
        <el-input
          v-model="form.cas_callback_url"
          placeholder="https://app.example.com/cas/callback"
        />
        <small>所有 CAS /cas/login?service=... 与票据校验均以此地址为安全白名单前缀。</small>
      </el-form-item>
      <el-form-item label="默认落地页路径（选填）" class="full">
        <el-input v-model="form.cas_login_url" placeholder="例如 /dashboard 或完整业务落地 URL" />
      </el-form-item>
      <el-form-item label="启用 CAS 3.0 单点登出 (SLO)">
        <el-switch v-model="form.slo_enabled" />
      </el-form-item>
      <el-form-item label="SLO 登出回调 URL">
        <el-input
          v-model="form.slo_url"
          :disabled="!form.slo_enabled"
          placeholder="https://app.example.com/cas/slo"
        />
      </el-form-item>
      <el-form-item label="授权到期日期（留空长期有效）">
        <el-date-picker
          v-model="form.expires_at"
          type="date"
          value-format="YYYY-MM-DD"
          placeholder="选择到期日期"
          style="width: 100%"
        />
      </el-form-item>
      <el-form-item label="快捷菜单图标（从 icons 目录选取）">
        <AssetPicker
          v-model="scForm.icon_url"
          category="icons"
          placeholder="选择 icons 目录中的图标文件（选填）"
        />
      </el-form-item>
      <el-form-item label="排序号">
        <el-input-number v-model="form.sort_order" :min="0" :max="9999" />
      </el-form-item>
      <el-form-item label="子系统图标（从 icons 目录选取或填 URL）" class="full">
        <AssetPicker
          v-model="form.icon_url"
          category="icons"
          placeholder="选择 icons 目录中的图标文件（各主题共用）"
        />
      </el-form-item>
      <el-form-item label="门户显示与状态" class="full">
        <div class="actions">
          <el-checkbox v-model="form.show_home">在统一门户展示</el-checkbox>
          <el-select v-model="form.status" style="width: 120px">
            <el-option label="启用" value="active" />
            <el-option label="停用" value="disabled" />
          </el-select>
        </div>
      </el-form-item>
      <el-form-item label="系统简介" class="full">
        <el-input v-model="form.description" type="textarea" :rows="2" />
      </el-form-item>
    </el-form>
    <template #footer="{ close }">
      <el-button :disabled="saving" @click="close">取消</el-button>
      <el-button type="primary" :loading="saving" @click="saveSubsystem">保存</el-button>
    </template>
  </AppDialog>

  <AppDrawer
    v-model="shortcutDrawerOpen"
    :title="`快捷菜单 · ${shortcutSub?.name || ''}`"
    size="640px"
  >
    <div class="actions" style="justify-content: flex-end; margin-bottom: 16px">
      <el-button type="primary" @click="openCreateShortcut">新增快捷入口</el-button>
    </div>
    <el-table :data="shortcuts" v-loading="loadingShortcuts" empty-text="暂无快捷菜单">
      <el-table-column label="序号" width="64" align="center">
        <template #default="{ $index }">
          <span class="mono muted">{{ $index + 1 }}</span>
        </template>
      </el-table-column>
      <el-table-column prop="name" label="名称" min-width="120" />
      <el-table-column prop="target_url" label="目标路径" min-width="200" />
      <el-table-column label="状态" width="90">
        <template #default="{ row }"><StatusBadge :value="row.status" /></template>
      </el-table-column>
      <el-table-column label="操作" width="140">
        <template #default="{ row }">
          <el-button link type="primary" @click="openEditShortcut(row)">编辑</el-button>
          <el-button link type="danger" @click="deleteShortcut(row)">删除</el-button>
        </template>
      </el-table-column>
    </el-table>
  </AppDrawer>

  <AppDialog
    v-model="scFormOpen"
    :title="scEditingId ? '编辑快捷入口' : '新增快捷入口'"
    size="small"
    :busy="scSaving"
  >
    <el-form label-position="top">
      <el-form-item label="快捷名称" required>
        <el-input v-model="scForm.name" placeholder="如：监控大屏、工单中心" />
      </el-form-item>
      <el-form-item label="目标业务路径" required>
        <el-input v-model="scForm.target_url" placeholder="例如 /screen/overview" />
      </el-form-item>
      <el-form-item label="快捷菜单图标（从 icons 目录选取）">
        <AssetPicker
          v-model="scForm.icon_url"
          category="icons"
          placeholder="选择 icons 目录中的图标文件（选填）"
        />
      </el-form-item>
      <el-form-item label="排序号">
        <el-input-number v-model="scForm.sort_order" :min="0" :max="9999" />
      </el-form-item>
      <el-form-item label="状态">
        <el-select v-model="scForm.status">
          <el-option label="启用" value="active" />
          <el-option label="停用" value="disabled" />
        </el-select>
      </el-form-item>
    </el-form>
    <template #footer="{ close }">
      <el-button :disabled="scSaving" @click="close">取消</el-button>
      <el-button type="primary" :loading="scSaving" @click="saveShortcut">保存</el-button>
    </template>
  </AppDialog>

  <TempPasswordDialog
    v-model="secretDialog.open"
    :title="secretDialog.title"
    label="子系统 App Secret（用于 POST /cas/authorized 授权校验）"
    :username="secretDialog.username"
    :secret="secretDialog.secret"
    note="App Secret 仅在创建或轮换时明文展示一次，数据库仅保存不可逆摘要。请立即复制并配置至对应业务系统。"
  />
</template>
