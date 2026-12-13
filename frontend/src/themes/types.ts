import type { Component } from 'vue';
import type { AuthUser, PortalSubsystem, PublicConfig, ThemePublicConfig } from '../api/types';

export type ThemeId = 'dark-tech' | 'zitonggou' | 'light-enterprise';

export interface LoginFormModel {
  username: string;
  password: string;
  captchaCode: string;
  rememberMe: boolean;
}

export interface LoginThemeProps {
  branding: PublicConfig['branding'];
  theme: ThemePublicConfig;
  form: LoginFormModel;
  error: string;
  loading: boolean;
  showCaptcha: boolean;
  captchaImage: string;
  cooldownSeconds: number;
  rememberLabel: string;
  sm2Enabled: boolean;
  serviceParam: string;
}

export interface PortalThemeProps {
  user: AuthUser;
  branding: PublicConfig['branding'];
  theme: ThemePublicConfig;
  subsystems: PortalSubsystem[];
  loading: boolean;
  error: string;
  expiringWarning: string;
  launchingId: string;
}

export interface ThemeModule {
  id: ThemeId;
  name: string;
  LoginView: Component;
  PortalView: Component;
}
