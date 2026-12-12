import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

export default defineConfig({
  plugins: [react()],

  // Cấu hình máy chủ phát triển cục bộ.
  server: {
    host: 'localhost',
    port: 5173,
    strictPort: true,
  },
});