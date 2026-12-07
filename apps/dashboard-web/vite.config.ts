import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

// Greenfield isolated app under apps/dashboard-web. No connection to the
// scientific engine in M1; API base is supplied via VITE_API_BASE_URL.
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
  },
  build: {
    outDir: 'dist',
  },
});
