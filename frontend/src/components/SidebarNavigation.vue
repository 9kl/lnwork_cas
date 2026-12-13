<script setup lang="ts">
import {
  DataBoard,
  User,
  Grid,
  Monitor,
  Document,
  Setting,
  HomeFilled,
} from '@element-plus/icons-vue';

export interface NavItem {
  path: string;
  label: string;
  icon: string;
}

export interface NavGroup {
  group: string;
  position?: 'main' | 'bottom';
  items: NavItem[];
}

defineProps<{
  groups: NavGroup[];
  path: string;
  collapsed?: boolean;
}>();

defineEmits<{ navigate: [] }>();

const icons: Record<string, unknown> = {
  overview: DataBoard,
  users: User,
  subsystems: Grid,
  sessions: Monitor,
  audit: Document,
  settings: Setting,
  portal: HomeFilled,
};

function isActive(target: string, current: string) {
  return current === target || current.startsWith(target + '/');
}
</script>

<template>
  <nav id="main-navigation" class="sidebar-navigation" :class="{ 'is-collapsed': collapsed }">
    <div class="sidebar-menu">
      <section
        v-for="section in groups.filter((g) => g.position !== 'bottom')"
        :key="section.group"
        class="nav-section"
      >
        <p v-if="section.group" class="nav-section-title">{{ section.group }}</p>
        <ul class="nav-items">
          <li v-for="item in section.items" :key="item.path">
            <router-link
              :to="item.path"
              class="nav-link"
              :class="{ active: isActive(item.path, path) }"
              :title="collapsed ? item.label : undefined"
              @click="$emit('navigate')"
            >
              <el-icon class="nav-icon"><component :is="icons[item.icon] || DataBoard" /></el-icon>
              <span class="nav-label">{{ item.label }}</span>
            </router-link>
          </li>
        </ul>
      </section>
    </div>
    <div v-if="groups.some((g) => g.position === 'bottom')" class="sidebar-footer">
      <ul class="nav-items">
        <li
          v-for="item in groups.filter((g) => g.position === 'bottom').flatMap((g) => g.items)"
          :key="item.path"
        >
          <router-link
            :to="item.path"
            class="nav-link"
            :class="{ active: isActive(item.path, path) }"
            :title="collapsed ? item.label : undefined"
            @click="$emit('navigate')"
          >
            <el-icon class="nav-icon"><component :is="icons[item.icon] || HomeFilled" /></el-icon>
            <span class="nav-label">{{ item.label }}</span>
          </router-link>
        </li>
      </ul>
    </div>
  </nav>
</template>
