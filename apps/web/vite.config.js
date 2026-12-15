import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react-swc';

// The API base URL is configured with VITE_API_URL (see .env.example);
// it defaults to the Django dev server in src/services/api.js.
export default defineConfig({
  plugins: [react()],
  server: {
    // 5174 (not Vite's default 5173) to avoid clashing with other local
    // Vite/React dev servers; keep in sync with CORS_ALLOWED_ORIGINS.
    port: 5174,
    host: true,
  },
});
