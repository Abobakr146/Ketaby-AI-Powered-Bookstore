import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react-swc';

// The Django API (apps/api) is reached through the dev-server proxy so the
// browser sees everything as SAME-ORIGIN. That matters for Django's session
// + CSRF cookies: cross-origin (localhost:5174 -> 127.0.0.1:8000) the SPA
// cannot read `document.cookie` and SameSite=Lax cookies are not sent.
//
// Set VITE_API_URL only if you want to bypass the proxy (e.g. a deployed API).
export default defineConfig({
  plugins: [react()],
  server: {
    // 5174 (not Vite's default 5173) to avoid clashing with other local
    // Vite/React dev servers; keep in sync with CORS_ALLOWED_ORIGINS.
    port: 5174,
    host: true,
    proxy: {
      '/graphql': { target: 'http://127.0.0.1:8000', changeOrigin: false },
      '/api': { target: 'http://127.0.0.1:8000', changeOrigin: false },
      // React admin SPA (run apps/admin on :5175 for live admin development;
      // the built bundle is served by Django at /admin/).
      '/admin': { target: 'http://127.0.0.1:8000', changeOrigin: false },
      // Legacy Django admin fallback.
      '/django-admin': { target: 'http://127.0.0.1:8000', changeOrigin: false },
      '/media': { target: 'http://127.0.0.1:8000', changeOrigin: false },
      '/static': { target: 'http://127.0.0.1:8000', changeOrigin: false },
    },
  },
});
