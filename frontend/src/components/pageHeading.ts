import type { InjectionKey, ShallowRef } from 'vue';

export interface PageHeading {
  title: string;
  description?: string;
}

export const pageHeadingKey: InjectionKey<ShallowRef<PageHeading | null>> = Symbol('pageHeading');
