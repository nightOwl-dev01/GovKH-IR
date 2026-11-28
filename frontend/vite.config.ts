import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'

// The API runs separately (uvicorn govkh.api:app --port 8000); /api is proxied to it in development.
export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    proxy: { '/api': process.env.GOVKH_API ?? 'http://127.0.0.1:8000' },
  },
})
