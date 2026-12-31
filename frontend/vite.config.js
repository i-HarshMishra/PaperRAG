import { defineConfig, loadEnv } from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, '..', '')
  const apiBase = env.VITE_API_BASE_URL || '/api'
  return {
    envDir: '..',
    plugins: [react(), tailwindcss()],
    server: {
      proxy: apiBase === '/api' ? { '/api': { target: 'http://127.0.0.1:8000', changeOrigin: true, rewrite: path => path.replace(/^\/api/, '') } } : undefined,
    },
  }
})
