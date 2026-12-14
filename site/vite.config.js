import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// Pendant le développement, les appels /api partent vers FastAPI : un seul domaine, pas de réglage CORS.
export default defineConfig({
  plugins: [react()],
  // allowedHosts : les adresses provisoires du tunnel Cloudflare, pour faire tester le site depuis ce PC.
  server: { port: 5173, proxy: { '/api': 'http://127.0.0.1:8000' }, allowedHosts: ['.trycloudflare.com'] },
  test: { environment: 'jsdom', setupFiles: './src/test-setup.js', globals: true },
})
