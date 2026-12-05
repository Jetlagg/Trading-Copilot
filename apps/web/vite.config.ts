import tailwindcss from '@tailwindcss/vite';
import react from '@vitejs/plugin-react';
import { defineConfig } from 'vite';

export default defineConfig({
  plugins: [react(), tailwindcss()],
  // พอร์ตนี้ต้องตรงกับ allowedOrigins ใน infra/cdk.json (CORS)
  server: { port: 5173, strictPort: true },
});
