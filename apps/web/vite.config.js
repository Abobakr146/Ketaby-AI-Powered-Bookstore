import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react-swc';

// The API base URL is configured with VITE_API_URL (see .env.example);
// it defaults to the Django dev server in src/services/api.js.
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    host: true,
  },
});
