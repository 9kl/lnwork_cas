import { defineAsyncComponent } from 'vue';
import type { ThemeId, ThemeModule } from './types';

export const themeRegistry: Record<ThemeId, ThemeModule> = {
  'dark-tech': {
    id: 'dark-tech',
    name: '深蓝科技风',
    LoginView: defineAsyncComponent(() => import('./dark-tech/LoginView.vue')),
    PortalView: defineAsyncComponent(() => import('./dark-tech/PortalView.vue')),
  },
  zitonggou: {
    id: 'zitonggou',
    name: '梓桐沟水库主题',
    LoginView: defineAsyncComponent(() => import('./zitonggou/LoginView.vue')),
    PortalView: defineAsyncComponent(() => import('./zitonggou/PortalView.vue')),
  },
  'light-enterprise': {
    id: 'light-enterprise',
    name: '政企清爽浅色风',
    LoginView: defineAsyncComponent(() => import('./light-enterprise/LoginView.vue')),
    PortalView: defineAsyncComponent(() => import('./light-enterprise/PortalView.vue')),
  },
};

export function resolveThemeModule(themeId?: string | null): ThemeModule {
  if (themeId && themeId in themeRegistry) {
    return themeRegistry[themeId as ThemeId];
  }
  return themeRegistry['dark-tech'];
}
