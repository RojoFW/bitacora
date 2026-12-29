import vue from '@vitejs/plugin-vue'
import { defineConfig } from 'vite'

export default defineConfig({
  plugins: [vue()],
  build: { assetsInlineLimit: 0 },
  server: { proxy: { '/api': process.env.PORTAL_API || 'http://127.0.0.1:80' } },
})
