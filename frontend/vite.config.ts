import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import path from 'path'
import fs from 'fs'

const backend = 'http://127.0.0.1:8002'
const indexHtml = path.join(__dirname, 'index.html')

// Browser page navigations/refreshes are document requests that accept HTML
// (Accept contains text/html). API calls (axios/fetch) send */* or
// application/json and must be proxied to FastAPI. This reliably distinguishes
// a page refresh from an API call on the same path (e.g. /employees/5 is both
// the EmployeeProfile page and a GET /employees/{id} API endpoint).
function spaBypass(req: any, res: any) {
  const accept = String(req?.headers?.accept || '')
  if (accept.includes('text/html')) {
    // Browser page navigation/refresh -> serve the SPA shell directly.
    const html = fs.readFileSync(indexHtml, 'utf-8')
    res.statusCode = 200
    res.setHeader('Content-Type', 'text/html; charset=utf-8')
    res.end(html)
    return true // handled
  }
  // Not a document request -> do not handle here; allow the proxy to forward.
  return undefined
}

export default defineConfig({
  plugins: [react()],
  resolve: {
    alias: {
      '@': path.resolve(__dirname, './src'),
    },
  },
  server: {
    host: '0.0.0.0',
    port: 3004,
    // SPA mode so unhandled client routes fall back to index.html.
    appType: 'spa',
    proxy: {
      // /auth has no conflicting page route.
      '/auth': {
        target: backend,
        changeOrigin: true,
      },
      // Use trailing slash so /face/verify-me etc. proxy but /faces/register (page) does not.
      '/face/': {
        target: backend,
        changeOrigin: true,
      },
      // Ambiguous prefixes: proxy real API calls, serve SPA for page navigations.
      '/employees': {
        target: backend,
        changeOrigin: true,
        bypass: spaBypass,
      },
      '/roles': {
        target: backend,
        changeOrigin: true,
        bypass: spaBypass,
      },
      '/attendance': {
        target: backend,
        changeOrigin: true,
        bypass: spaBypass,
      },
    },
  },
})