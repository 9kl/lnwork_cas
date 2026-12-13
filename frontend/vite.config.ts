import { defineConfig } from 'vite';
import vue from '@vitejs/plugin-vue';

export default defineConfig({
  plugins: [vue()],
  base: '/ui/',
  server: {
    port: 5181,
    strictPort: true,
    proxy: {
      '/api': { target: process.env.CAS_BACKEND || 'http://127.0.0.1:8443', changeOrigin: true },
      '/cas': { target: process.env.CAS_BACKEND || 'http://127.0.0.1:8443', changeOrigin: true },
    },
  },
  build: {
    outDir: '../src/lnwork_cas/web/ui',
    emptyOutDir: true,
    rollupOptions: {
      output: {
        manualChunks: {
          'element-plus': ['element-plus'],
          vue: ['vue', 'vue-router', 'pinia'],
        },
      },
    },
  },
});
