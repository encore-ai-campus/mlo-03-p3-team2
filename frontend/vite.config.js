import vue from '@vitejs/plugin-vue'
import { fileURLToPath } from 'node:url'
import { defineConfig, loadEnv } from 'vite'
import { replayMedia } from './replayMedia.js'

const pages = ['index.html', 'login.html', 'signup.html', 'studio.html'].map(page => (
  fileURLToPath(new URL(page, import.meta.url))
))
const root = fileURLToPath(new URL('.', import.meta.url))

export default defineConfig(({ mode }) => ({
  plugins: [vue(), replayMedia(loadEnv(mode, root, 'REPLAY_').REPLAY_MEDIA_DIR)],
  build: {
    rollupOptions: { input: pages },
  },
  server: {
    proxy: {
      '/api': { target: 'http://127.0.0.1:8000', ws: true },
    },
  },
}))
