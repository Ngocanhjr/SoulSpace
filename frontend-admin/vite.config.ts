import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'

const localModeration = process.env.SOULSPACE_LOCAL_MODERATION === '1'
const proxy = {
  ...(localModeration ? { '/api/admin/moderation': 'http://127.0.0.1:8013' } : {}),
  '/api': process.env.SOULSPACE_BACKEND_URL || 'http://127.0.0.1:8080',
}
const server = { port: 5174, strictPort: true, proxy, host: localModeration ? '127.0.0.1' : undefined }

export default defineConfig({
  base: './',
  plugins: [react(), tailwindcss()],
  define: {
    'import.meta.env.VITE_SOULSPACE_LOCAL_MODERATION': JSON.stringify(localModeration),
  },
  server,
  preview: server,
})
