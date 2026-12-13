export interface PasswordSecurityStatus {
  must_change_password: boolean;
  must_change_reason: '' | 'first_login' | 'temp_password' | 'password_expired';
  is_temp_password: boolean;
  temp_password_expired: boolean;
  temp_password_expires_at: string | null;
  password_changed_at: string | null;
  password_expires_at: string | null;
  password_expired: boolean;
  password_expiring_soon: boolean;
  days_until_expiry: number | null;
  locked: boolean;
  locked_until: string | null;
}

export interface AuthUser {
  id: string;
  username: string;
  display_name: string;
  phone: string;
  email: string;
  department: string;
  job_title: string;
  avatar_url?: string;
  is_super_admin: boolean;
  status: 'active' | 'disabled';
  default_subsystem_id?: string | null;
  last_login_at: string | null;
  last_login_ip: string;
  security: PasswordSecurityStatus;
}

export interface AdminUser extends AuthUser {
  password_never_expires: boolean;
  failed_login_count: number;
  remark: string;
  created_at: string | null;
  updated_at: string | null;
}

export interface ThemePreviewPalette {
  bg: string;
  surface: string;
  accent: string;
  text: string;
}

export interface ThemeMeta {
  id: 'dark-tech' | 'zitonggou' | 'light-enterprise';
  name: string;
  description: string;
  mode: 'dark' | 'light';
  preview: ThemePreviewPalette;
}

export interface ThemePublicConfig {
  active_theme: 'dark-tech' | 'zitonggou' | 'light-enterprise';
  login_bg_url: string;
  login_bg_type: '' | 'image' | 'video';
  portal_bg_url: string;
  portal_bg_type: '' | 'image' | 'video';
}

export interface AssetItem {
  filename: string;
  category: 'backgrounds' | 'icons';
  media_type: 'image' | 'video';
  size: number;
  mtime: number;
  url: string;
}

export interface AssetListResponse {
  category: 'backgrounds' | 'icons';
  directory: string;
  url_prefix: string;
  allowed_extensions: string[];
  items: AssetItem[];
}

export interface PublicConfig {
  branding: {
    site_title: string;
    portal_title: string;
    copyright: string;
    support_text: string;
    login_tips: string;
    logo_url: string;
    login_bg_url: string;
  };
  theme?: ThemePublicConfig;
  sm2: {
    enabled: boolean;
    public_key: string;
    cipher_mode: 0 | 1;
  };
  cas?: {
    sso_session_ttl: number;
    sso_remember_ttl: number;
  };
  password_policy: {
    min_length: number;
    max_length: number;
    max_age_days: number;
    warn_days: number;
    history_count: number;
  };
}

export interface PortalShortcut {
  id: string;
  subsystem_id: string;
  name: string;
  target_url: string;
  icon_url: string;
  remark: string;
}

export interface PortalSubsystem {
  id: string;
  app_code: string;
  name: string;
  description: string;
  icon_url: string;
  cas_entry_url: string;
  shortcuts: PortalShortcut[];
}

export interface AdminSubsystem {
  id: string;
  app_code: string;
  name: string;
  description: string;
  icon_url: string;
  icon_resolved_url?: string;
  cas_callback_url: string;
  cas_login_url: string;
  slo_url: string;
  slo_enabled: boolean;
  app_secret_prefix: string;
  expires_at: string | null;
  show_home: boolean;
  sort_order: number;
  status: 'active' | 'disabled';
  auth_state: 'active' | 'expired' | 'disabled';
  shortcut_count: number;
  created_by: string;
  created_at: string | null;
  updated_at: string | null;
}

export interface AdminShortcut {
  id: string;
  subsystem_id: string;
  subsystem_name: string;
  name: string;
  target_url: string;
  icon_url: string;
  icon_resolved_url?: string;
  sort_order: number;
  status: 'active' | 'disabled';
  remark: string;
  created_at: string | null;
  updated_at: string | null;
}

export interface ActiveSession {
  id: string;
  user_id: string;
  username: string;
  display_name: string;
  state: 'active' | 'expired' | 'revoked';
  is_current: boolean;
  remember_me: boolean;
  client_ip: string;
  user_agent: string;
  service_count: number;
  remaining_seconds: number;
  created_at: string | null;
  last_seen_at: string | null;
  expires_at: string | null;
  revoked_at: string | null;
}

export interface AuditLogItem {
  id: number;
  actor_user_id: string | null;
  actor_username: string;
  action: string;
  target_type: string;
  target_id: string;
  status: string;
  client_ip: string;
  user_agent: string;
  detail: Record<string, unknown>;
  created_at: string | null;
}

export interface PaginatedResult<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
}
