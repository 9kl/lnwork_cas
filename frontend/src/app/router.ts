import { createRouter, createWebHashHistory } from 'vue-router';
import { ElMessage } from 'element-plus';
import { useAuthStore } from '../stores/auth';
import type { NavGroup } from '../components/SidebarNavigation.vue';

export const adminNavigation: NavGroup[] = [
  {
    group: '身份认证总览',
    items: [
      { path: '/admin/overview', label: '安全总览', icon: 'overview' },
    ],
  },
  {
    group: '身份与接入',
    items: [
      { path: '/admin/users', label: '用户管理', icon: 'users' },
      { path: '/admin/subsystems', label: '接入子系统', icon: 'subsystems' },
    ],
  },
  {
    group: '安全运营',
    items: [
      { path: '/admin/sessions', label: '活跃会话', icon: 'sessions' },
      { path: '/admin/audit-logs', label: '审计日志', icon: 'audit' },
      { path: '/admin/settings', label: '安全策略与配置', icon: 'settings' },
    ],
  },
  {
    group: '',
    position: 'bottom',
    items: [
      { path: '/portal', label: '返回应用门户', icon: 'portal' },
    ],
  },
];

export const router = createRouter({
  history: createWebHashHistory(),
  routes: [
    { path: '/', redirect: '/portal' },
    {
      path: '/login',
      component: () => import('./Login.vue'),
      meta: { standalone: true, public: true },
    },
    {
      path: '/force-change-password',
      component: () => import('./ForceChangePassword.vue'),
      meta: { standalone: true, public: true },
    },
    {
      path: '/portal',
      component: () => import('./Portal.vue'),
      meta: { standalone: true },
    },
    {
      path: '/profile',
      component: () => import('./Profile.vue'),
      meta: { standalone: true },
    },
    { path: '/admin', redirect: '/admin/overview' },
    {
      path: '/admin/overview',
      component: () => import('../features/admin/Overview.vue'),
      meta: { admin: true },
    },
    {
      path: '/admin/users',
      component: () => import('../features/admin/Users.vue'),
      meta: { admin: true },
    },
    {
      path: '/admin/subsystems',
      component: () => import('../features/admin/Subsystems.vue'),
      meta: { admin: true },
    },
    {
      path: '/admin/sessions',
      component: () => import('../features/admin/Sessions.vue'),
      meta: { admin: true },
    },
    {
      path: '/admin/audit-logs',
      component: () => import('../features/admin/AuditLogs.vue'),
      meta: { admin: true },
    },
    {
      path: '/admin/settings',
      component: () => import('../features/admin/Settings.vue'),
      meta: { admin: true },
    },
    { path: '/:pathMatch(.*)*', redirect: '/portal' },
  ],
});

router.beforeEach(async (to) => {
  const auth = useAuthStore();
  if (to.meta.public) {
    return true;
  }
  await auth.restore();
  if (!auth.user) {
    return { path: '/login', query: { redirect: to.fullPath } };
  }
  if (to.meta.admin && !auth.user.is_super_admin) {
    ElMessage.warning('无权访问管理控制台，仅限超级管理员操作');
    return '/portal';
  }
  return true;
});
