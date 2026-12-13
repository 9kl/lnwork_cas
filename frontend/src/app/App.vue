<script setup lang="ts">
import { computed, onBeforeUnmount, provide, ref, shallowRef } from 'vue';
import { useRoute, useRouter } from 'vue-router';
import { ElMessage, ElMessageBox } from 'element-plus';
import { Expand, Fold, User } from '@element-plus/icons-vue';
import { adminNavigation } from './router';
import { useAuthStore } from '../stores/auth';
import { confirmAction } from '../components/confirm';
import { pageHeadingKey, type PageHeading } from '../components/pageHeading';
import AppDrawer from '../components/AppDrawer.vue';
import HeaderClock from '../components/HeaderClock.vue';
import PasswordDrawer from '../components/PasswordDrawer.vue';
import ProductBrand from '../components/ProductBrand.vue';
import SidebarNavigation from '../components/SidebarNavigation.vue';

const route = useRoute();
const router = useRouter();
const auth = useAuthStore();

const narrowScreen = window.matchMedia('(max-width: 900px)');
const mobileScreen = window.matchMedia('(max-width: 639px)');
const narrow = ref(narrowScreen.matches);
const mobile = ref(mobileScreen.matches);
const manualCollapsed = ref<boolean | null>(null);
const mobileOpen = ref(false);
const passwordOpen = ref(false);
const confirmingLogout = ref(false);
const heading = shallowRef<PageHeading | null>(null);

provide(pageHeadingKey, heading);

const collapsed = computed(() => manualCollapsed.value ?? narrow.value);
const isStandalone = computed(() => Boolean(route.meta.standalone));

const fallbackTitle = computed(() => {
  const flat = adminNavigation.flatMap((g) => g.items);
  return flat.find((i) => route.path.startsWith(i.path))?.label || '统一身份认证管理台';
});

function resizeNavigation() {
  narrow.value = narrowScreen.matches;
  mobile.value = mobileScreen.matches;
  manualCollapsed.value = null;
  mobileOpen.value = false;
}

function toggleNavigation() {
  if (mobile.value) mobileOpen.value = !mobileOpen.value;
  else manualCollapsed.value = !collapsed.value;
}

async function signOut() {
  mobileOpen.value = false;
  passwordOpen.value = false;
  ElMessageBox.close();
  await auth.logout();
  router.replace('/login');
}

async function handleLogout() {
  if (confirmingLogout.value) return;
  confirmingLogout.value = true;
  try {
    await confirmAction(
      '确认退出统一身份认证登录？已接入的业务系统将同步收到单点登出通知。',
      '登出确认',
      { confirmButtonText: '退出登录', type: 'warning' },
    );
    await signOut();
  } catch {
    // cancelled
  } finally {
    confirmingLogout.value = false;
  }
}

async function handlePasswordChanged() {
  ElMessage.success('密码修改成功，请使用新密码重新登录');
  await signOut();
}

function handleUnauthorized() {
  if (!route.meta.public) {
    ElMessage.warning('登录会话已失效，请重新登录');
    void signOut();
  }
}

window.addEventListener('cas:unauthorized', handleUnauthorized);
narrowScreen.addEventListener('change', resizeNavigation);
mobileScreen.addEventListener('change', resizeNavigation);

onBeforeUnmount(() => {
  window.removeEventListener('cas:unauthorized', handleUnauthorized);
  narrowScreen.removeEventListener('change', resizeNavigation);
  mobileScreen.removeEventListener('change', resizeNavigation);
});
</script>

<template>
  <router-view v-if="isStandalone" />
  <div v-else class="app-shell" :class="{ collapsed: !mobile && collapsed }">
    <aside v-if="!mobile" class="sidebar" aria-label="后台管理导航">
      <router-link to="/admin/overview" class="sidebar-brand">
        <ProductBrand title="LNWORK CAS" subtitle="统一身份认证管理台" />
      </router-link>
      <SidebarNavigation :groups="adminNavigation" :path="route.path" :collapsed="collapsed" />
    </aside>

    <div class="app-main">
      <header class="topbar">
        <div class="topbar-leading">
          <el-button
            text
            :aria-label="mobile ? '打开导航' : collapsed ? '展开导航' : '收起导航'"
            @click="toggleNavigation"
          >
            <el-icon size="20">
              <Expand v-if="mobile || collapsed" />
              <Fold v-else />
            </el-icon>
          </el-button>
          <div class="topbar-heading">
            <h1>{{ heading?.title || fallbackTitle }}</h1>
            <p v-if="heading?.description">{{ heading.description }}</p>
          </div>
        </div>

        <div class="topbar-actions">
          <HeaderClock />
          <el-button size="small" @click="passwordOpen = true">
            <el-icon style="margin-right: 4px"><User /></el-icon>
            {{ auth.user?.display_name || auth.user?.username }}
          </el-button>
          <el-button size="small" :disabled="confirmingLogout" @click="handleLogout">登出</el-button>
        </div>
      </header>

      <main class="content">
        <router-view />
      </main>
    </div>

    <AppDrawer
      v-if="mobile"
      v-model="mobileOpen"
      direction="ltr"
      size="260px"
      title="LNWORK CAS 管理台"
    >
      <SidebarNavigation
        :groups="adminNavigation"
        :path="route.path"
        @navigate="mobileOpen = false"
      />
    </AppDrawer>

    <PasswordDrawer
      v-model="passwordOpen"
      :username="auth.user?.username || ''"
      @changed="handlePasswordChanged"
    />
  </div>
</template>
