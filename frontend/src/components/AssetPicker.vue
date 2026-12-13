<script setup lang="ts">
import { computed, onMounted, ref } from 'vue';
import { Refresh, VideoCamera } from '@element-plus/icons-vue';
import { apiRequest } from '../api/client';
import type { AssetItem, AssetListResponse } from '../api/types';

const props = withDefaults(
  defineProps<{
    modelValue: string;
    category: 'backgrounds' | 'icons';
    placeholder?: string;
  }>(),
  { placeholder: '请选择目录中的文件（留空使用主题默认）' },
);

const emit = defineEmits<{ 'update:modelValue': [value: string] }>();

const loading = ref(false);
const items = ref<AssetItem[]>([]);
const directory = ref('');
const urlPrefix = ref('');

function formatSize(bytes: number): string {
  if (bytes >= 1024 * 1024) return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
  if (bytes >= 1024) return `${Math.round(bytes / 1024)} KB`;
  return `${bytes} B`;
}

async function refresh() {
  loading.value = true;
  try {
    const res = await apiRequest<AssetListResponse>(`/api/admin/assets?category=${props.category}`);
    items.value = res.items;
    directory.value = res.directory;
    urlPrefix.value = res.url_prefix;
  } catch {
    items.value = [];
  } finally {
    loading.value = false;
  }
}

const selectedItem = computed(() => items.value.find((i) => i.filename === props.modelValue) || null);

const previewUrl = computed(() => {
  const val = (props.modelValue || '').trim();
  if (!val) return '';
  if (selectedItem.value) return selectedItem.value.url;
  if (val.startsWith('http://') || val.startsWith('https://') || val.startsWith('/')) return val;
  if (urlPrefix.value) return `${urlPrefix.value}/${encodeURIComponent(val)}`;
  return '';
});

const previewIsVideo = computed(() => {
  if (selectedItem.value) return selectedItem.value.media_type === 'video';
  const clean = (props.modelValue || '').split('?')[0].toLowerCase();
  return clean.endsWith('.mp4');
});

onMounted(refresh);
</script>

<template>
  <div class="asset-picker">
    <div class="asset-picker__row">
      <el-select
        :model-value="modelValue"
        filterable
        clearable
        allow-create
        default-first-option
        :loading="loading"
        :placeholder="placeholder"
        @update:model-value="emit('update:modelValue', String($event || ''))"
      >
        <el-option
          v-for="item in items"
          :key="item.filename"
          :label="item.filename"
          :value="item.filename"
        >
          <div class="asset-option">
            <img
              v-if="item.media_type === 'image'"
              :src="item.url"
              :alt="item.filename"
              class="asset-option__thumb"
            />
            <span v-else class="asset-option__video-badge">
              <el-icon><VideoCamera /></el-icon>
            </span>
            <span class="asset-option__name">{{ item.filename }}</span>
            <span class="asset-option__meta">{{ formatSize(item.size) }}</span>
          </div>
        </el-option>
      </el-select>
      <el-button :loading="loading" title="刷新服务器资源目录" @click="refresh">
        <el-icon><Refresh /></el-icon>
      </el-button>
    </div>

    <div v-if="previewUrl" class="asset-picker__preview">
      <video
        v-if="previewIsVideo"
        :src="previewUrl"
        muted
        loop
        autoplay
        playsinline
        class="preview-media"
      />
      <img v-else :src="previewUrl" alt="资源预览" class="preview-media" />
      <div class="preview-info">
        <code>{{ modelValue }}</code>
        <small>{{ previewIsVideo ? 'MP4 动态视频背景' : '静态图片资源' }}</small>
      </div>
    </div>

    <small v-if="directory">
      资源目录：<code>{{ directory }}</code>（放入文件后点右侧刷新即可选用）
    </small>
  </div>
</template>

<style scoped>
.asset-picker {
  width: 100%;
  display: grid;
  gap: 8px;
}

.asset-picker__row {
  display: flex;
  gap: 8px;
  align-items: center;
}

.asset-picker__row .el-select {
  flex: 1;
}

.asset-option {
  display: flex;
  align-items: center;
  gap: 10px;
}

.asset-option__thumb {
  width: 24px;
  height: 24px;
  object-fit: cover;
  border-radius: 4px;
  background: var(--cas-surface-alt);
  flex-shrink: 0;
}

.asset-option__video-badge {
  width: 24px;
  height: 24px;
  border-radius: 4px;
  background: rgba(37, 99, 235, 0.2);
  color: var(--cas-link);
  display: grid;
  place-items: center;
  flex-shrink: 0;
}

.asset-option__name {
  flex: 1;
  overflow: hidden;
  text-overflow: ellipsis;
}

.asset-option__meta {
  font-size: 12px;
  color: var(--cas-muted);
}

.asset-picker__preview {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 8px 12px;
  background: var(--cas-surface-alt);
  border: 1px solid var(--cas-border);
  border-radius: 8px;
}

.preview-media {
  width: 72px;
  height: 44px;
  object-fit: cover;
  border-radius: 6px;
  background: #000;
  flex-shrink: 0;
}

.preview-info {
  min-width: 0;
  display: grid;
  gap: 2px;
}

.preview-info code {
  font-size: 12px;
  color: var(--cas-text);
}
</style>
