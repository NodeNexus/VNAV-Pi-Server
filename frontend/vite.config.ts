import tailwindcss from '@tailwindcss/vite';
import react from '@vitejs/plugin-react';
import { defineConfig } from 'vite';

export default defineConfig({
  base: './',
  plugins: [react(), tailwindcss()],
  build: { assetsInlineLimit: 0 }, // the server only allows fonts that come from itself, none inside the style sheet
  server: {
    port: 3000,
    proxy: { '/api': 'http://127.0.0.1:3050', '/ws': { target: 'ws://127.0.0.1:3050', ws: true } },
  },
});
