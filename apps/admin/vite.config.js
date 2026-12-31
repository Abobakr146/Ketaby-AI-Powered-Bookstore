import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react-swc';

// Dev: served by Vite at http://localhost:5175/admin/ with API routes proxied
// to the Django API on :8000 (same-origin cookies/CSRF, like apps/web).
// Build: emitted into Django's static dir and served by Django at /admin/.
export default defineConfig(({ command }) => ({
  plugins: [react()],
  base: command === 'serve' ? '/admin/' : '/static/admin-app/',
  build: {
    outDir: '../api/app/static/admin-app',
    emptyOutDir: true,
    manifest: true,
  },
  server: {
    port: 5175,
    host: true,
    proxy: {
      '/api': { target: 'http://127.0.0.1:8000', changeOrigin: false },
      '/graphql': { target: 'http://127.0.0.1:8000', changeOrigin: false },
      '/media': { target: 'http://127.0.0.1:8000', changeOrigin: false },
    },
  },
  test: {
    environment: 'jsdom',
    globals: true,
    setupFiles: './src/test/setup.js',
    css: false,
  },
}));
