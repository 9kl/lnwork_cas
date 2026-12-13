import { defineStore } from 'pinia';
import { ref } from 'vue';
import { apiRequest } from '../api/client';
import type { AuthUser, PublicConfig } from '../api/types';

export interface PendingPasswordChange {
  token: string;
  reason: 'first_login' | 'temp_password' | 'password_expired' | '';
  username: string;
  displayName: string;
  service: string;
}

const PUBLIC_CONFIG_CACHE_KEY = 'lnwork_cas_public_config_v1';

declare global {
  interface Window {
    __CAS_BOOTSTRAP__?: PublicConfig;
  }
}

function readInitialPublicConfig(): PublicConfig | null {
  if (typeof window !== 'undefined' && window.__CAS_BOOTSTRAP__) {
    try {
      window.localStorage.setItem(
        PUBLIC_CONFIG_CACHE_KEY,
        JSON.stringify(window.__CAS_BOOTSTRAP__),
      );
    } catch {
      // ignore storage quota errors
    }
    return window.__CAS_BOOTSTRAP__;
  }
  if (typeof window !== 'undefined') {
    try {
      const raw = window.localStorage.getItem(PUBLIC_CONFIG_CACHE_KEY);
      if (raw) return JSON.parse(raw) as PublicConfig;
    } catch {
      // ignore malformed cache
    }
  }
  return null;
}

export const useAuthStore = defineStore('auth', () => {
  const user = ref<AuthUser | null>(null);
  const publicConfig = ref<PublicConfig | null>(readInitialPublicConfig());
  const initialized = ref(false);
  const pendingPasswordChange = ref<PendingPasswordChange | null>(null);

  function persistPublicConfig(data: PublicConfig) {
    publicConfig.value = data;
    if (data.branding?.site_title && typeof document !== 'undefined') {
      document.title = data.branding.site_title;
    }
    if (typeof window !== 'undefined') {
      try {
        window.localStorage.setItem(PUBLIC_CONFIG_CACHE_KEY, JSON.stringify(data));
      } catch {
        // ignore storage quota errors
      }
    }
  }

  async function loadPublicConfig(force = false): Promise<PublicConfig> {
    if (publicConfig.value && !force) {
      return publicConfig.value;
    }
    const data = await apiRequest<PublicConfig>('/api/public/config', {
      suppressUnauthorizedEvent: true,
    });
    persistPublicConfig(data);
    return data;
  }

  async function restore(force = false): Promise<AuthUser | null> {
    if (initialized.value && !force) {
      return user.value;
    }
    try {
      const me = await apiRequest<AuthUser>('/api/auth/me', {
        suppressUnauthorizedEvent: true,
      });
      user.value = me;
    } catch {
      user.value = null;
    } finally {
      initialized.value = true;
    }
    return user.value;
  }

  function setUser(next: AuthUser | null) {
    user.value = next;
    initialized.value = true;
  }

  function setPendingPasswordChange(pending: PendingPasswordChange | null) {
    pendingPasswordChange.value = pending;
  }

  async function logout() {
    try {
      await apiRequest('/api/auth/logout', {
        method: 'POST',
        suppressUnauthorizedEvent: true,
      });
    } catch {
      // ignore network failure on logout
    } finally {
      user.value = null;
      pendingPasswordChange.value = null;
      initialized.value = true;
    }
  }

  return {
    user,
    publicConfig,
    initialized,
    pendingPasswordChange,
    persistPublicConfig,
    loadPublicConfig,
    restore,
    setUser,
    setPendingPasswordChange,
    logout,
  };
});
