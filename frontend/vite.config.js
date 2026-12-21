import vue from '@vitejs/plugin-vue'
import { defineConfig } from 'vite'
import { fileURLToPath } from 'node:url'

const pages = ['index.html', 'login.html', 'signup.html'].map(page => (
  fileURLToPath(new URL(page, import.meta.url))
))

export default defineConfig({
  plugins: [vue()],
  build: {
    rollupOptions: {
      input: pages,
    },
  },
  server: {
    proxy: {
      '/api': { target: 'http://127.0.0.1:8000', ws: true },
    },
  },
})
