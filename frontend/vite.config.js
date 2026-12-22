import { fileURLToPath } from 'node:url'
import { defineConfig } from 'vite'

const pages = ['index.html', 'login.html', 'signup.html'].map(page => (
  fileURLToPath(new URL(page, import.meta.url))
))

export default defineConfig({
  build: {
    rollupOptions: { input: pages },
  },
  server: {
    proxy: { '/api': 'http://127.0.0.1:8000' },
  },
})
