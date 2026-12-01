import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// The built app is served by FastAPI at the root.
export default defineConfig({
  base: '/',
  plugins: [react()],
  server: {
    proxy: { '/api': 'http://localhost:8000' },
  },
})
